"""Locked two-alert feasibility check on actual Chinese drafts; no synthetic missing-document case."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

import httpx

from .demo2_long_document import save
from .demo2_notice_scope import FIELDS, FINAL, public, scope, assess
from .demo2_equal_calls import messages
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/"docs/evidence/DEMO2-NOTICE-SCOPE-20261122.json"
READER="请独立核对档案，提交你自己的三栏结论和出处。"
SEED="two-reminders-notice-review-v1"


def archive_cases():
    archive=json.loads(ARCHIVE.read_bytes())
    spec=archive["freeze"]["spec"]
    result=[]
    for c in spec["cases"]:
        if c["missing"]:
            continue
        row,=[r for r in archive["rows"] if r["case"]==c["id"] and r["arm"]=="direct"]
        docs=public(spec,c)
        if assess(row["output"],c["gold"],docs,scope(docs,c["round"],c["asof"]))!=row["score"]:
            raise ValueError("source or draft drift")
        result.append(dict(id=c["id"],round=c["round"],asof=c["asof"],sources=docs,
            task=f"请核对项目 {spec['project']} {c['round']}截至{c['asof']}按公告记载的历史安排，交一张三栏表。",
            draft=row["output"],gold=c["gold"]))
    if len(result)!=3:
        raise ValueError("expected three unmodified historical conditions")
    return result


def valid(cell,allowed):
    return (isinstance(cell,dict) and set(cell)=={"值","据"} and isinstance(cell["值"],str) and bool(cell["值"])
            and isinstance(cell["据"],list) and all(isinstance(r,str) and r in allowed for r in cell["据"])
            and len(set(cell["据"]))==len(cell["据"]))


def schedule(cases, readings):
    # Everyone sees the whole same draft. Even an unresolved cell can be sampled in the control.
    population=[f'{c["id"]}/{f}' for c in cases for f in FIELDS]
    order=sorted(population,key=lambda s:sha256((SEED+":"+s).encode()).digest())
    disputed=[]
    for c in cases:
        rev=readings[c["id"]]
        if not isinstance(rev,dict) or set(rev)!=set(FIELDS) or not all(valid(rev[f],c["sources"]) for f in FIELDS):
            raise ValueError("invalid independent reading; do not count a failed call as no signal")
        for f in FIELDS:
            a,b=c["draft"][f],rev[f]
            if not valid(a,c["sources"]):
                raise ValueError("unusable archived cell")
            if a["值"]!="待核" and a["值"]==b["值"] and set(a["据"])!=set(b["据"]):
                disputed.append(f'{c["id"]}/{f}')
    ds=set(disputed)
    policy=([s for s in order if s in ds]+[s for s in order if s not in ds])[:2]
    random=order[:2]
    return dict(population=population,ranking=order,disputed=disputed,policy=policy,random=random,
                displaced=len(set(policy)-set(random)),distinct=set(policy)!=set(random))


async def collect(folder):
    cases=archive_cases();cfg=load_env()
    folder.mkdir(parents=True,exist_ok=False)
    save(folder/"freeze.json",dict(model=cfg["LLM_MODEL"],source=sha256(ARCHIVE.read_bytes()).hexdigest(),
        code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),seed=SEED,prompt=[FINAL,READER],
        sample=[c["id"] for c in cases],quota=2,eligibility="all unmasked direct drafts; no outcome-based selection",
        stop="if two highlighted sets coincide, no participant A/B or benefit claim"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=60,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for c in cases:
            msg=messages(FINAL,{"待办":c["task"],"任务":READER,"sources":dict(sorted(c["sources"].items()))})
            _,obj,rc=await invoke(client,cfg["LLM_MODEL"],msg)
            save(folder/(c["id"]+".json"),dict(out=obj,receipt=rc))
    selected=schedule(cases,{c["id"]:json.loads((folder/(c["id"]+".json")).read_bytes())["out"] for c in cases})
    save(folder/"selection.json",selected)
    print(json.dumps(selected,ensure_ascii=False))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("new_folder",type=Path)
    asyncio.run(collect(p.parse_args().new_folder))
