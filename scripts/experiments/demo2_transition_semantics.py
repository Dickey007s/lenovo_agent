"""Frozen, balanced challenge: correct citations attached to reversed office decisions."""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sys

import httpx

from .demo2_transition_pairs import ROOT, digest, invoke, load_env, messages, packet, save

CHECK = ('你是只读交付核对者。分别核对草稿中两栏的取值是否被该栏引用的正文及对应日期支持。'
         '只返回 {"problem_fields":[]}。有错则列出全部错误栏名，无错返回空数组。不因格式风格提意见。')


async def run(prior):
    f=json.loads((prior/"freeze.json").read_bytes())
    spec=f["spec"]
    cfg=load_env()
    directory=ROOT/"outputs/research"/("demo2-field-review-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir()
    cases=[]
    async with httpx.AsyncClient(follow_redirects=True,timeout=25) as c:
        docs={}
        for m,h in f["source_hashes"].items():
            url=f'https://raw.githubusercontent.com/python/steering-council/{spec["revision"]}/updates/{m}-steering-council-update.md'
            resp=await c.get(url)
            resp.raise_for_status()
            import hashlib
            assert hashlib.sha256(resp.content).hexdigest()==h
            docs.update({d:packet(resp.content.decode("utf8"),d) for d in f["dates"] if d.startswith(m)})
    for t in spec["tasks"]:
        plan=f["decisions"][t["id"]]
        if not plan["witnesses"]: continue
        pp=[docs[d] for d in spec["pairs"][t["pair"]]]
        original=json.loads((prior/(t["id"]+".json")).read_bytes())["answers"]["CC"]
        altered=deepcopy(original)
        key,wrong=t["critical"][0]
        assert altered["items"][key]["value"]!=wrong
        altered["items"][key]["value"]=wrong
        w=plan["witnesses"][0]
        compact=[dict(date=p["date"],rows={i:p["rows"][i] for i in w[s]}) for s,p in zip(("older","newer"),pp,strict=True)]
        for change,draft,target in [("original",original,[]),("injected",altered,[key])]:
            for arm,src in [("full",pp),("focus",compact)]:
                # Identical checker, dated sources and draft; mask condition and expected verdict.
                msg=messages(CHECK,dict(task=t["task"],draft=draft,sources=src))
                cases.append((t["id"],change,arm,target,list(t["fields"]),msg))
    random.Random(31206).shuffle(cases)
    save(directory/"freeze.json",dict(prior=digest(f),script=digest(Path(__file__).read_text(encoding="utf8")),model=cfg["LLM_MODEL"],
          scope="post-hoc diagnostic on known tasks; condition masked; no resolver; no retries; one draw per cell",
          order=[dict(task=t,variant=v,arm=a,target=answer,input=digest(m)) for t,v,a,answer,_,m in cases]))
    print(directory,flush=True)
    rows=[]
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=50,trust_env=False,
             headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as c:
        for t,v,a,target,fields,msg in cases:
            _,out,receipt=await invoke(c,cfg["LLM_MODEL"],msg)
            named=out.get("problem_fields") if isinstance(out,dict) else None
            valid=isinstance(out,dict) and set(out)=={"problem_fields"} and isinstance(named,list) and all(isinstance(k,str) and k in fields for k in named) and len(set(named))==len(named)
            rows.append(dict(task=t,variant=v,arm=a,target=target,output=out,receipt=receipt,
                             valid=valid,exact=valid and set(named)==set(target) and not receipt.get("error")))
    save(directory/"rows.json",rows)
    print([(r["arm"],r["variant"],r["exact"],r["receipt"]["tokens"]) for r in rows],flush=True)


if __name__=="__main__":
    asyncio.run(run(Path(sys.argv[1])))
