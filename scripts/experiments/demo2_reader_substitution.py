"""Complete the second 2x2: replace a reader with verbatim evidence, not an empty slot."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_message_credit import MERGE, ROOT, credit, digest, invoke, load_env, messages, verdict
from .demo2_message_controls import rewrap


async def run(first, second):
    def read(p): return json.loads(p.read_bytes())
    freeze=read(first/"freeze.json")
    assert read(second/"freeze.json")["original_digest"]==digest(freeze)
    cfg=load_env()
    assert cfg["LLM_MODEL"]==freeze["model"]
    directory=ROOT/"outputs/research"/("demo2-reader-substitution-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir()
    def write(name,data):
        with (directory/name).open("x",encoding="utf8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
    write("freeze.json",dict(original=first.name,cards=second.name,model=cfg["LLM_MODEL"],
          plan="CC,NN known; add NC,CN before seeing either hybrid; no retries; alternate order; all four always contain both note slots; only complete schemas for semantic credit."))
    rows=[]
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for i,(cid,rep) in enumerate(freeze["order"]):
            old,control=[read(p/f"{cid}.{rep}.json") for p in (first,second)]
            assert control["original_digest"]==digest(old)
            c=next(c for c in freeze["spec"]["cases"] if c["id"]==cid)
            src={s:q for s,(_,q) in c["sources"].items()}
            cards=[{s:src[s] for s in pair} for pair in [["S1","S2"],["S3","S4"]]]
            notes=[old["notes"][k] for k in ("A","B")]
            scores={"CC":control["routes"]["cards"]["strict"],"NN":old["scores"]["AB"]}
            cost={"CC":control["tokens"]["cards"], "NN":old["route_tokens"]["AB"]}
            hybrids={}
            for arm in (["NC","CN"] if i%2==0 else ["CN","NC"]):
                slot=arm.index("N")
                packets=[notes[j] if ch=="N" else cards[j] for j,ch in enumerate(arm)]
                p=dict(task=c["task"],fields=c["fields"],sources=src,notes=packets)
                _,result,rc=await invoke(client,cfg["LLM_MODEL"],messages(MERGE,p))
                reader=old["calls"]["reader_"+("A","B")[slot]]
                cost[arm]=rc["tokens"]+reader["tokens"] if rc.get("tokens") and reader.get("tokens") else None
                scores[arm]=verdict(result,c)
                hybrids[arm]=dict(receipt=rc,answer=result,rewrapped=verdict(rewrap(result,c),c))
            ok={k:int(v["passed"]) for k,v in scores.items()}
            complete=all(v["schema"] for v in scores.values())
            a=(ok["NC"]-ok["CC"]+ok["NN"]-ok["CN"])/2
            b=(ok["CN"]-ok["CC"]+ok["NN"]-ok["NC"])/2
            assert a+b==ok["NN"]-ok["CC"]
            r=dict(case=cid,rep=rep,scores=scores,tokens=cost,hybrids=hybrids,
                   credit=dict(A=a,B=b,interaction=ok["NN"]-ok["NC"]-ok["CN"]+ok["CC"]) if complete else None)
            write(f"{cid}.{rep}.json",r)
            rows.append(r)
    print(directory,flush=True)
    for r in rows: print(r["case"],r["rep"],{k:v["passed"] for k,v in r["scores"].items()},r["credit"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("first",type=Path)
    p.add_argument("second",type=Path)
    a=p.parse_args()
    asyncio.run(run(a.first,a.second))
