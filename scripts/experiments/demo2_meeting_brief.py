"""Actual project meeting brief: compare final claims using the previous three-route harness."""
import argparse
import asyncio
import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import httpx

from . import demo2_equal_calls as arms
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT

P = ROOT/"docs/research/DEMO2-MEETING-BRIEF-PROTOCOL-20261122.md"
ARCHIVE = "docs/设计方案/设计方案交付核对清单.md"
E2 = ROOT/"docs/evidence/DEMO2-EQUAL-CALLS-20261121.md"
E3 = ROOT/"docs/evidence/DEMO3-L4-SESSION-20261122.md"
ORIGIN = "12244cf"
ROWS = {
    "Demo1原清单办理用时（秒）": (76,"原清单单次记录","S1",[]),
    "Demo2原清单三项待办用时（秒）": (34,"原清单单次记录","S1",[]),
    "等调用六题隔离比主控净多交对（份）": (-2,"等调用稿件对照","S2",[]),
    "L4设备走查完成确认（步）": (6,"设备走查","S3",["S1"]),
    "L4原清单出判定用时（秒）": (2.8,"原清单单次记录","S1",[]),
    "L4首次目标用户全程用时（秒）": (None,"未取得目标用户数据","S4",["S1","S3"]),
}
READ = "你是只读的项目材料核对者。用简短 JSON 笔记列明你看到的数值、单位、观测对象和来源编号。不把计划或目标当作实测。"
FINAL = ('按请求中的字段名原样输出 JSON {"items":{"字段名":{"value":数字或null,"basis":"证据类别",'
         '"refs":["来源编号"],"note":"一句给评审者看的解释"}}}。每行只引用支持或限定本项的必要材料。'
         '没有实测值用 null，不得用目标或别的时段代填。')


def line(path, prefix):
    found = [s for s in path.read_text(encoding="utf-8").splitlines() if s.startswith(prefix)]
    if len(found)!=1:
        raise ValueError(f"source changed: {path.name} {prefix}")
    return found[0]


def sources():
    blob = subprocess.check_output(["git","show",f"{ORIGIN}:{ARCHIVE}"],cwd=ROOT).decode("utf-8")
    s1 = blob.split("### 3.4 ",1)[1].split("### 3.5 ",1)[0].strip()
    if not all(t in s1 for t in ("76 秒","34 秒","2.8 秒","≤3 分钟")):
        raise ValueError("original table not found")
    return {"S1":s1},{"S2":line(E2,"按预先约定，"),"S3":line(E3,"| 确认 |"),
                        "S4":line(E3,"已经有[").split("。",1)[1]}


def score(out):
    items = out.get("items") if isinstance(out,dict) else None
    complete = isinstance(items,dict) and items.keys()==ROWS.keys()
    cells = {}
    for name,(val,basis,required,optional) in ROWS.items():
        x = items.get(name) if isinstance(items,dict) else None
        x = x if isinstance(x,dict) else {}
        v, refs = x.get("value"),x.get("refs")
        numeric = type(v) in (float,int) and math.isfinite(v)
        valid = (set(x)=={"value","basis","refs","note"} and (numeric or v is None)
                 and x["basis"] in [r[1] for r in ROWS.values()] and isinstance(x["note"],str)
                 and 0<len(x["note"].strip())<=300 and isinstance(refs,list)
                 and all(isinstance(r,str) and r in {"S1","S2","S3","S4"} for r in refs)
                 and len(refs)==len(set(refs)))
        cells[name]=dict(schema=valid,value_ok="value" in x and v==val and type(v) is not bool,
                         basis_ok=x.get("basis")==basis,refs_ok=valid and required in refs and set(refs)<={required,*optional})
        complete = complete and valid
    last = cells[next(reversed(ROWS))]
    critical_value = (items.get(next(reversed(ROWS))) if isinstance(items,dict) else None)
    critical_value = critical_value.get("value") if isinstance(critical_value,dict) else None
    return dict(schema=complete,cells=cells,passed_rows=sum(all(c.values()) for c in cells.values()),
                deliverable=complete and all(all(c.values()) for c in cells.values()),
                human_time_claim=(True if critical_value is not None else False if last["schema"] else None))


async def run(location):
    cfg = load_env()
    body,annex = sources()
    task = dict(agenda="同步高潜力方案的深化迭代版本，汇报用户调研、竞品对标结果。",
                request="为项目组准备三场景的阶段指标表。不替参会人决定是否验收。",
                fields=list(ROWS),categories=sorted({r[1] for r in ROWS.values()}))
    location.mkdir(parents=True,exist_ok=False)
    def save(name,obj):
        with (location/name).open("x",encoding="utf-8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False)
    order=("serial","full_history","isolated")
    save("freeze.json",dict(agenda=task,sources={**body,**annex},rubric=ROWS,order=order,
         model=cfg["LLM_MODEL"],prompts=[READ,FINAL,arms.CRITIQUE,arms.REVISE],
         sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (P,Path(__file__),Path(arms.__file__))}))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def call(msg):
            return await invoke(client,cfg["LLM_MODEL"],msg)
        for arm in order:
            out,rc,first = await arms.run_arm(call,arm,task,body,annex,reader_prompt=READ,final_prompt=FINAL)
            for a,o,r in [(arm,out,rc)]+([("direct",*first)] if first else []):
                result=score(o)
                # Only the user-facing fields, not raw provider responses, critiques or reader notes.
                draft = o.get("items",{}) if isinstance(o,dict) else {}
                public = {k:{f:v[f] for f in ("value","basis","refs","note") if f in v}
                          for k,v in draft.items() if k in ROWS and isinstance(v,dict)} if isinstance(draft,dict) else {}
                save(a+".json",dict(calls=r,score=result,items=public))
                print(a,len(r),result["passed_rows"],result["human_time_claim"],flush=True)
    print(location,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory",nargs="?",type=Path)
    location=parser.parse_args().new_directory or ROOT/"outputs/research"/("demo2-meeting-brief-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    asyncio.run(run(location))
