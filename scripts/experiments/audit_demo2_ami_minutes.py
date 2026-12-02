"""Localize a public AMI omission before/after validation, without exposing provider payloads."""
import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
from unittest.mock import patch

from services.api.app.application import minutes_splitter as ms
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import digest


EXTRA = ("单列人工分工时，识别纪要的记录体裁：行动栏常写成“角色：交付物”或“姓名 + 名词短语”，不一定含有承诺动词。"
    "若某人已被分派设计、研究、汇报等工作，先保留其明确职责原句作为 human_commitments；"
    "不要因为 AI 不能代做就删除，也不要替他启动。已做的陈述、讨论过的话题或没有明确对象的猜测不纳入。"
    "同一任务的不同记录可作为上下文，不得把别处未提供的职责补出来。引用保留输入语言和原拼写。")


async def audit(root,candidate=False):
    f=json.loads((root/"freeze.json").read_bytes())
    cfg=load_env()
    rows=[]
    for meeting,pair in f["minutes"].items():
        for arm,text in pair.items():
            parsed={}
            counts={}
            read=ms._model_object
            def observe(body):
                raw=read(body)
                for name,field in [("human_commitments","commitment_quote"),("todos","source_quote")]:
                    arr=raw.get(name)
                    counts[name]=len(arr) if isinstance(arr,list) else None
                    parsed[name]=[{"quote":q,"matches":text.count(q) if q else 0}
                        for item in arr if isinstance(item,dict)
                        for q in [item.get(field)] if isinstance(q,str)] if isinstance(arr,list) else None
                return raw
            with patch.object(ms,"_model_object",observe), patch.object(ms,"_SYSTEM",ms._SYSTEM+(EXTRA if candidate else "")):
                result=await ms.split_minutes(text,base_url=cfg["LLM_BASE_URL"],api_key=cfg["LLM_API_KEY"],
                    model=cfg["LLM_MODEL"])
            row=dict(meeting=meeting,arm=arm,digest=digest(text),counts=counts,proposed=parsed,result=result.model_dump())
            rows.append(row)
            print(meeting,arm,{k:len(v) if v is not None else None for k,v in parsed.items()},
                  len(result.human_followups),len(result.todos),flush=True)
    name=("candidate-" if candidate else "checkout-")+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json"
    with (root/name).open("x",encoding="utf8") as stream: json.dump(rows,stream,ensure_ascii=False,indent=2)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--candidate",action="store_true")
    args=p.parse_args()
    asyncio.run(audit(args.root,args.candidate))
