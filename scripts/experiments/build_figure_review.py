"""Match original Word captions, media and PDF raster objects before publishing a review index."""
import hashlib
import argparse
import io
import json
import re
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "docs/设计方案"
BASE = "个人办公及移动办公场景交互设计方案_v2.0"
COMMIT = "12244cff35bbd6b7f7c7d433cc841fd770b93d6f"
# The adjacent evidence is deliberately not a blanket verification of the pictured screen.
GATES = [
    ("CT-C1","方案范围","三个入口是否属于同一工作台？另标办公与个人出行的范围决定。","设计方案交付核对清单.md"),
    ("CT-C6","架构说明","指出哪一步由模型提议、哪一步由服务端决定。不把架构图当作运行回执。","../ARCHITECTURE.md"),
    ("MT-B1","停止条件","给一处重复引文：要选来源位置，还是决定业务口径？","../design/DEMO1-STOP-CONDITIONS-20261121.md"),
    ("CT-C2","入口原型","从空白草稿切换入口，确认仅浏览或切换不会创建任务。","prototype/b1_entry.html"),
    ("MT-B1","停点原型","说清哪个分支停了、谁来补什么；不要把疑点当成已批准。","prototype/b2_stop.html"),
    ("MT-B2","证据核对","从问题看到原文位置；另问该原文是否真的支持本结论。","prototype/b3_review.html"),
    ("MT-B2","决断原型","未选口径时不能代选；先独立选择，再查看建议。","prototype/b3_decide.html"),
    ("MT-B1","技术依据","用已定位、无命中和重复命中三种材料，区分决断与定位恢复。","../design/DEMO1-STOP-CONDITIONS-20261121.md"),
    ("MT-A1","交付单位","同一份纪要确认前不启动；摘要与另交项谁收、各交几份？","../evidence/DEMO2-SEPARATE-REMAINDER-20261122.html"),
    ("MT-A1","逐项取舍","只勾选一份摘要，应只启动这一项，不按原句数创建任务。","../evidence/DEMO2-CONFIRM-GROUP-20261122.md"),
    ("MT-A3","双停点原型","分别找出真的待人判断和分析前被拦的位置，说明绿色是否代表答对。","figma/demo2-two-stops/review.html"),
    ("MT-A2b","委派证据","同一待办为何值得再派？列救回、改坏与补查；不得用速度抵消错稿。","../evidence/DEMO2-MEETING-BRIEF-20261122.html"),
    ("MT-C1","分级流程","区分风险等级、可做动作、已发生动作。L4 并非一律允许发送。","../design/OFFICE-RULE-DICTIONARY-20261121.md"),
    ("MT-C1","六级增补","旧图是五个显式案例；另查 L0 是否为静默读取，而非第六个办理按钮。","../evidence/DEMO3-L0-AND-LEVEL-GUIDE-20261121.md"),
    ("MT-C2","判定解释","问设计师能否解释五因子，另收两人独立答卷。原图不作一致率成绩。","用户验收/Demo3-设计师独立判级-v1/主持人说明.md"),
    ("MT-C1","澄清原型","未选定对象时不创建；分别核对内部与外部对象，不能说澄清后一律降级。","prototype/b8_c06.html"),
    ("CT-C4","移动办理","核对收件人、正文、影响后才登记；三步暂缓不可算成办理完成。","../evidence/DEMO3-L4-SESSION-20261122.md"),
    ("MT-C1","五因子规则","五因子解释为何判此级，不等于八个问题投票。用同级不同处置验证。","../design/OFFICE-RULE-DICTIONARY-20261121.md"),
]
FACTS = [
    "原件覆盖三个办公方案。独立个人出行方案或书面范围变更仍缺。",
    "原架构图与当前分层说明可查。图上的模块不代表都已作生产集成。",
    "有停止条件表及固定正反例；尚无任意办公任务的缺事实检测保证。",
    "保留原标注入口图。本次核对图版，不视为新版入口的人测。",
    "保留原图的停点与处理人标注。目标用户能否分清两者未测。",
    "原审查图能定位核对位置。引文位置真实不保证语义有支撑。",
    "原决断图保留先选后看建议的设计。没有独立使用者选错率。",
    "有唯一命中、找不到、多处命中的受控检查；不证明模型发现所有冲突。",
    "已实测限定合交与另交；不写计数时仍有错归组反例。",
    "已有只选一项只启动一项的运行与浏览器记录；不代表每次分组正确。",
    "已有同纪要两种停点的回放。六屏增补未回写云端，真人辨识尚未验。",
    "已有同题同调用的主控、串行与隔离稿。没有通用正收益或真人减负结论。",
    "有十个固定策略边界对照；不是面向任意企业制度的自动判定。",
    "原图 L1–L5，已有 L0 静默示例和六级速查；原图没有被改成六个按钮。",
    "原五因子展示可查；两位设计师的一致率尚无正式回收。",
    "原图展示一次特定澄清。此页未复测两个对象在当前版本的全部结果。",
    "有六步确认和三步暂缓的设备记录；首次目标用户全程用时未测。",
    "现行词典区分五个判级因子与八个解释维度。会议版 D01–D14 原表未追回。",
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git_blob(name):
    return subprocess.check_output(["git","show",f"{COMMIT}:docs/设计方案/{name}"],cwd=ROOT)


def normalized(s):
    return "".join(s.split())


def thumb(path):
    with Image.open(path) as im:
        return im.convert("RGB").resize((96,64),Image.Resampling.LANCZOS)


def build():
    doc = git_blob(BASE+".docx")
    if sha(doc) != sha((DIR/(BASE+".docx")).read_bytes()):
        raise ValueError("Local Word does not match peer release")
    checklist = git_blob("设计方案交付核对清单.md").decode()
    named = dict((int(n),p) for n,p in re.findall(r"(?m)^\| 图 (\d+) \|[^\n]*?`(figures/[^\n`]+\.png)`",checklist))
    assert sorted(named)==list(range(1,19))
    originals = {n:thumb(DIR/name) for n,name in named.items()}
    with ZipFile(io.BytesIO(doc)) as z:
        rels={node.get("Id"):node.get("Target") for node in ET.fromstring(z.read("word/_rels/document.xml.rels"))}
        ps=list(ET.fromstring(z.read("word/document.xml")).find("{*}body"))
        rows=[]
        for i,p in enumerate(ps):
            s="".join(t.text or "" for t in p.findall(".//{*}t")).strip()
            m=re.fullmatch(r"图\s*(\d+)\s+(.+)",s)
            if not m or p.tag.rsplit("}",1)[-1]!="p":
                continue
            n=int(m[1])
            embeds=ps[i-1].findall(".//{*}blip")
            assert len(embeds)==1, s
            rid=next(v for k,v in embeds[0].attrib.items() if k.endswith("}embed"))
            pic=z.read("word/"+rels[rid])
            assert pic==(DIR/named[n]).read_bytes()==git_blob(named[n])
            gate,kind,question,link=GATES[n-1]
            assert (DIR/link).is_file()
            rows.append(dict(n=n,title=m[2],image=named[n],sha=sha(pic),gate=gate,kind=kind,fact=FACTS[n-1],
                             group="总览" if n<3 else "Demo 1" if n<=8 else "Demo 2" if n<=12 else "Demo 3",
                             question=question,evidence=link))
    assert [r["n"] for r in rows]==list(range(1,19))
    pdf=DIR/(BASE+".pdf")
    pages=subprocess.check_output(["pdftotext","-layout","-enc","UTF-8",str(pdf),"-"]).decode().split("\f")
    images=subprocess.check_output(["pdfimages","-list",str(pdf)]).decode("ascii").splitlines()
    layout=[(int(m[1]),int(m[2])) for s in images if (m:=re.match(r"^\s*(\d+)\s+(\d+)\s+image\s",s))]
    assert len(layout)==18
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdfimages","-png",str(pdf),str(Path(tmp)/"fig")],check=True)
        matched=set()
        for page,idx in layout:
            raster=thumb(Path(tmp)/f"fig-{idx:03d}.png")
            ranking=sorted((sum(ImageStat.Stat(ImageChops.difference(raster,t)).mean)/3,n) for n,t in originals.items())
            (error,n),(second,_) = ranking[:2]
            if n in matched or error>5 or second-error<1:
                raise ValueError(f"Ambiguous PDF object {idx}: {ranking[:2]}")
            matched.add(n)
            row=rows[n-1]
            needle=normalized(f"图{n}"+row["title"])
            captions=[i for i,p in enumerate(pages,1) if needle in normalized(p)]
            assert len(captions)==1, row["title"]
            row.update(image_page=page,caption_page=captions[0],pdf_object_index=idx,thumbnail_mae=round(error,3))
    return dict(word_sha=sha(doc),pdf_sha=sha(pdf.read_bytes()),index_sha=sha(json.dumps(rows,sort_keys=True).encode()),
                commit=COMMIT,pdf=pdf.name,rows=rows)


def bundle(new_zip,data,viewer):
    # Preserve repository-relative first-hop evidence links, without walking private directories.
    paths={viewer,DIR/data["pdf"]}
    for r in data["rows"]:
        paths.add(DIR/r["image"])
        evidence=(DIR/r["evidence"]).resolve()
        paths.add(evidence)
        if evidence.parent == DIR/"prototype":
            for target in re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',evidence.read_text(encoding="utf-8")):
                paths.add((evidence.parent/target).resolve())
    with ZipFile(new_zip,"x",compression=ZIP_DEFLATED) as z:
        z.writestr("index.html", '<!doctype html><meta charset="utf-8"><title>逐图核对</title>'
                   '<meta http-equiv="refresh" content="0;url=docs/设计方案/十八图逐图验收.html">'
                   '<a href="docs/设计方案/十八图逐图验收.html">打开逐图核对</a>')
        for f in sorted(paths):
            z.write(f,f.relative_to(ROOT))
    print("bundle:",len(paths)+1,"entries")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle",type=Path,help="Write a new portable review ZIP without overwriting prior feedback")
    args=parser.parse_args()
    data=build()
    template=Path(__file__).with_name("figure_review.template.html").read_text(encoding="utf-8")
    assert template.count("FIGURE_DATA")==1
    out=DIR/"十八图逐图验收.html"
    out.write_text(template.replace("FIGURE_DATA",json.dumps(data,ensure_ascii=False).replace("<","\\u003c")),encoding="utf-8")
    if args.bundle:
        bundle(args.bundle,data,out)
    print([(r["n"],r["image_page"],r["caption_page"]) for r in data["rows"]])
