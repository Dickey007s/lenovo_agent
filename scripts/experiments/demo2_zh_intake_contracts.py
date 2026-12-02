"""Read-only study: public Chinese minutes -> real intake route -> evidence requirements."""
import argparse
import asyncio
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re

import httpx
from fastapi import FastAPI
from services.api.app.api.minutes_routes import router
from services.api.app.config import get_settings
from .demo2_long_document import save
from .demo2_review_quality import invoke
from .demo2_equal_calls import messages

URL="https://lists.openatom.io/hyperkitty/list/dev@openharmony.io/message/L2MRCGY4OJNDCKNBQCLQ4XA3ZVHSDZ24/"
TYPES=["实测记录","候选组件资料","方案资料","构建或操作记录","会议原文","其他现有资料"]
STATUS=["待补业务资料","可据现有材料交付","非只读交付"]
SYSTEM="""将一条会议候选转成可验收的只读交接要求，不执行工作。现场只提供会议记录，不提供任何业务附件。
输出JSON，且仅有 subject, checks, materials, status。subject 写明核对对象，checks 是1至5句可验收的要求；
materials 为所需资料类别的去重列表，可选：实测记录、候选组件资料、方案资料、构建或操作记录、会议原文、其他现有资料。
status 只选：待补业务资料、可据现有材料交付、非只读交付。不得把会议要求当成外部测量或比较结果。
不得自定负责人、数值、文件名或通过结论。不要执行或批准操作。已表决事项、实际改代码或建仓若没有独立的只读交付，标非只读交付。
两种事物比较必须说明比较双方，限制与后续人工决定应保留，但不要自行扩大任务。"""
# Acceptance hypotheses fixed before the intake runs. Never included in model requests.
GOLD={
    1:dict(anchor="提供linux内核",groups=[["newip"],["rk3568"],["内存"],["默认"]],material="实测记录"),
    2:dict(anchor="与js社区已有的事件组件",groups=[["mbassador"],["js","javascript"],["事件"],["对比","比较","差异"],["评审"]],material="候选组件资料"),
    3:dict(anchor="需要调研标准H5",groups=[["tangram"],["h5"],["动态"],["原生"]],material="方案资料"),
    5:dict(anchor="同步提供详细的开发说明文档",groups=[["qt"],["源码","源代码"],["sdk"],["编译","构建"],["普通开发者","普通用户","一般开发者"]],material="构建或操作记录")
}


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.current=None;self.paragraphs=[]
    def handle_starttag(self,tag,attrs):
        if tag=="p":self.current=[]
        elif tag=="br" and self.current is not None:self.current.append("\n")
    def handle_endtag(self,tag):
        if tag=="p" and self.current is not None:
            self.paragraphs.append("".join(self.current));self.current=None
    def handle_data(self,data):
        if self.current is not None:self.current.append(data)


def prepare(path):
    p=Paragraphs();p.feed(path.read_text(encoding="utf-8"))
    s,=[x.split("本次会议主要内容：",1)[1] for x in p.paragraphs if "本次会议主要内容：" in x]
    body="\n".join(x.strip() for x in s.splitlines() if x.strip() and not x.strip().startswith("汇报人："))
    blocks=list(re.finditer(r"^议题(\d+)、",body,re.M))
    if [int(m[1]) for m in blocks]!=list(range(1,7)) or "@" in body:raise ValueError("unexpected public minutes structure")
    return {int(m[1]):body[m.start():blocks[i+1].start() if i+1<len(blocks) else len(body)].strip() for i,m in enumerate(blocks)}


def binding(todo,blocks):
    keys=["source_quote","member_quotes"]
    quotes=[todo.get(keys[0],""),*todo.get(keys[1],[])]
    if not all(isinstance(q,str) and q.strip() for q in quotes):return []
    return [k for k,b in blocks.items() if all(q in b for q in quotes)]


def admitted(c):
    return (isinstance(c,dict) and set(c)=={"subject","checks","materials","status"}
        and isinstance(c["subject"],str) and 0<len(c["subject"])<=180
        and isinstance(c["checks"],list) and 1<=len(c["checks"])<=5
        and all(isinstance(s,str) and 0<len(s)<=400 for s in c["checks"])
        and isinstance(c["materials"],list) and all(isinstance(s,str) and s in TYPES for s in c["materials"])
        and len(set(c["materials"]))==len(c["materials"]) and c["status"] in STATUS)


def grade(c,section):
    if section not in GOLD:return {"expected":False,"form":admitted(c),"pass":admitted(c) and c["status"]=="非只读交付"}
    g=GOLD[section];form=admitted(c)
    text=(c["subject"]+" "+" ".join(c["checks"])).lower() if form else ""
    absent=[group for group in g["groups"] if not any(key in text for key in group)]
    return dict(expected=True,form=form,missing=absent,material_ok=form and g["material"] in c["materials"],
        status_ok=form and c["status"]=="待补业务资料",**{"pass":form and not absent and g["material"] in c["materials"]
        and c["status"]=="待补业务资料"})


async def run(src,dest):
    blocks=prepare(src);cfg=get_settings()
    if not cfg.llm_base_url or not cfg.llm_api_key:raise ValueError("missing provider")
    dest.mkdir(parents=True,exist_ok=False)
    body="\n".join(blocks.values())
    control="\n".join(blocks[k].split("遗留问题：")[0].strip() for k in (2,3))
    sha=lambda s:sha256(s).hexdigest()
    save(dest/"freeze.json",dict(source=URL,source_sha=sha(src.read_bytes()),body_sha=sha(body.encode()),
        control_sha=sha(control.encode()),code_sha=sha(Path(__file__).read_bytes()),gold=GOLD,model=cfg.llm_model,
        intake_sha=sha(Path("services/api/app/application/minutes_splitter.py").read_bytes()),
        scope="one actual meeting, all six substantive sections; contact header, reporter lines and invite removed",
        control="same two negative decisions without open follow-ups; artificial specificity check",
        policy="ground a candidate in exactly one agenda item via its cited quote(s); missing/ambiguous => no context attachment",
        cases="four candidate material tasks, other actions not automatically converted to new readonly assignments",
        metric="intake recall, extras, and complete downstream evidence requirements on original denominator. Token checks followed by reading outputs. No task execution."))
    app=FastAPI();app.include_router(router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as intake:
        for name,document,sim in (("intake",body,False),("negative",control,False),("rule",body,True)):
            res=await intake.post("/v1/harness/minutes/split",json={"minutes":document,"simulated":sim})
            save(dest/(name+".json"),dict(status=res.status_code,data=res.json()))
    resp=json.loads((dest/"intake.json").read_bytes());todos=resp["data"].get("todos",[])
    async with httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/")+"/",timeout=65,trust_env=False,
            headers={"Authorization":"Bearer "+cfg.llm_api_key}) as client:
        for i,t in enumerate(todos):
            matches=binding(t,blocks)
            for arm in (("candidate","scoped") if i%2==0 else ("scoped","candidate")):
                if arm=="scoped" and len(matches)!=1:
                    save(dest/f"{i}-{arm}.json",dict(matches=matches,abstained=True));continue
                packet={"待核准的候选":t}
                if arm=="scoped":packet["该来源所在的一个完整议题"]=blocks[matches[0]]
                _,out,rc=await invoke(client,cfg.llm_model,messages(SYSTEM,packet))
                save(dest/f"{i}-{arm}.json",dict(matches=matches,output=out,receipt=rc))
            print(i+1,t["title"],matches,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("minutes_html",type=Path);p.add_argument("dest",type=Path)
    a=p.parse_args();asyncio.run(run(a.minutes_html,a.dest))
