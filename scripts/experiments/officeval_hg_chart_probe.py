"""Frozen exploratory native-chart observation; no grades, model or rendering."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[2]
RULES = {
    "pie": r"饼(?:状|形)?图|\bpie chart\b",
    "col": r"(?:柱形|柱状)图|\bcolumn chart\b",
    "bar": r"(?:横向|水平)(?:条形|条状|柱形|柱状)图|\bhorizontal bar chart\b",
    "line": r"折线图|\bline chart\b",
}
AMBIG = r"例如|比如|示例|可选|任选|可用|可采用|可以|建议|或|替代|不(?:要|得|用|必|需|限)|无需|禁止|避免|而非|而不是|\b(?:or|optional|example|not|instead)\b"


def requested(instruction, units):
    # Require one unambiguous workbook output, not an input workbook used to author slides.
    if len(units) != 1 or Path(units[0]["name"]).suffix.lower() != ".xlsx":
        return [], "非唯一 XLSX 交付"
    matched = set()
    for clause in re.split(r"[。！？；;\n]", instruction):
        kinds = {k for k, pat in RULES.items() if re.search(pat, clause, re.I)}
        if not kinds:
            continue
        if re.search(AMBIG, clause, re.I):
            return [], "图表条款含否定、示例或选择"
        if not re.search(r"创建|制作|绘制|生成|插入|添加|使用|展示|呈现|绘图|包括|包含|\b(?:create|add|insert|generate|plot)\b", clause, re.I):
            return [], "图表名称未与明确要求同句"
        # Consume horizontal wording before matching the overlapping vertical pattern.
        if "bar" in kinds and not re.search(RULES["col"], re.sub(RULES["bar"], "", clause, flags=re.I), re.I):
            kinds.discard("col")
        matched.update(kinds)
    return sorted(matched), "" if matched else "无明确受支持图类要求"


S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P = "http://schemas.openxmlformats.org/package/2006/relationships"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
D = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def native_counts(path):
    counts = Counter()
    if not path.exists():
        return counts
    if path.is_symlink() or path.stat().st_size > 128*1024**2:
        raise ValueError("uninspectable workbook")
    with ZipFile(path) as z:
        if len(z.namelist()) > 20000 or len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("ambiguous/oversize package")
        budget = 48*1024**2
        cache = {}
        def xml(n):
            nonlocal budget
            if n not in cache:
                size=z.getinfo(n).file_size
                if size > min(12*1024**2,budget):
                    raise ValueError("inspection bound")
                budget-=size
                b=z.read(n)
                if b"<!" in b or b"\0" in b:
                    raise ValueError("unsupported xml")
                cache[n]=ET.fromstring(b)
            return cache[n]
        def linked(parent, node, kind):
            dirname, base = posixpath.split(parent)
            side=posixpath.join(dirname,"_rels",base+".rels")
            rid=node.get(f"{{{R}}}id")
            if not rid or side not in z.namelist(): return None
            hits=[x for x in xml(side).findall(f"{{{P}}}Relationship") if x.get("Id")==rid]
            if len(hits)!=1: return None
            x=hits[0]
            if x.get("Type")!=R+"/"+kind or x.get("TargetMode","Internal")!="Internal": return None
            target=unquote(x.get("Target",""))
            if not target or any(c in target for c in ("\\",":","?","#")): return None
            n=posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join(dirname,target))
            return n if n in z.namelist() else None
        book="xl/workbook.xml"
        seen=set()
        for sheet in xml(book).findall(f"{{{S}}}sheets/{{{S}}}sheet"):
            ws=linked(book,sheet,"worksheet")
            if not ws: continue
            for d in xml(ws).findall(f"{{{S}}}drawing"):
                dr=linked(ws,d,"drawing")
                if not dr: continue
                for anchor in xml(dr):
                    if anchor.tag not in {f"{{{D}}}{t}" for t in ("twoCellAnchor","oneCellAnchor","absoluteAnchor")}: continue
                    for ref in anchor.findall(f"{{{D}}}graphicFrame/{{{A}}}graphic/{{{A}}}graphicData[@uri='{C}']/{{{C}}}chart"):
                        ch=linked(dr,ref,"chart")
                        if not ch or ch in seen: continue
                        seen.add(ch)
                        kinds=set()
                        for plot in xml(ch).findall(f"{{{C}}}chart/{{{C}}}plotArea"):
                            for component in plot:
                                if component.find(f"{{{C}}}ser") is None: continue
                                if component.tag in {f"{{{C}}}pieChart",f"{{{C}}}pie3DChart"}: kinds.add("pie")
                                if component.tag in {f"{{{C}}}lineChart",f"{{{C}}}line3DChart"}: kinds.add("line")
                                if component.tag in {f"{{{C}}}barChart",f"{{{C}}}bar3DChart"}:
                                    direction=component.find(f"{{{C}}}barDir")
                                    if direction is not None and direction.get("val") in ("col","bar"): kinds.add(direction.get("val"))
                        counts.update(kinds)
    return counts


def report(root):
    m=json.loads((root/"manifest.json").read_bytes())
    lines=["# HG20 原生图表结构观察（探索性）","",
           "规则先于读取交件冻结；不使用官方分、参考答案或模型调用。只检查唯一 XLSX 交付且指令明确要求的图类。趋势图不自动解释为折线。非适用题不作判断。",
           "各格为与要求相符且从工作表、绘图锚点可达、含系列节点的图表部件数，按“要求图类”顺序。0 仅指 native_not_located，图片等表示可能存在；缺交件单列。不能证明系列绑定正确、数据正确或任务完成。组合图同一部件的每种类型最多计一次。",
           "",f"规则及探针 SHA-256：`{sha256(Path(__file__).read_bytes()).hexdigest()}`。","",
           "| 题目 | 要求图类 / 弃判原因 | F | B | G | S | D |","|---|---|---|---|---|---|---|"]
    for k in m["tasks"]:
        units=m["contracts"][k]["units"]
        instruction=json.loads((REPO/"outputs/ov-full-data/tasks"/(k+".json")).read_bytes())["instruction"]
        kinds,reason=requested(instruction,units)
        cells=[]
        for a in "FBGSD":
            folder=root/a/k
            result=json.loads((folder/"result.json").read_bytes())
            if not kinds: cell="不适用"
            elif result["status"]=="infrastructure_error": cell="基础设施异常"
            else:
                path=folder/"delivery"/units[0]["name"]
                try:
                    counts=native_counts(path)
                    cell="/".join(str(counts[v]) for v in kinds) if path.is_file() else "无交件"
                except Exception as e:
                    cell="无法检查："+type(e).__name__
            cells.append(cell)
        lines.append("| "+" | ".join([k,reason or "/".join(kinds),*cells])+" |")
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    body=report(args.root)
    with args.output.open("x",encoding="utf-8") as f:
        f.write(body)
