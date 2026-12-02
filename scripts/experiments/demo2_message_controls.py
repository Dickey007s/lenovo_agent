"""Post-hoc mechanism controls: the same source grouping without generated reader notes."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_message_credit import MERGE, ROOT, SPEC, credit, digest, invoke, load_env, messages, verdict


def rewrap(raw, case):
    # No inference: allow only the missing outer key. Bare values still lack citations.
    if isinstance(raw,dict) and set(raw)==set(case["fields"]):
        return {"items":raw}
    return raw


async def run(archive):
    freeze=json.loads((archive/"freeze.json").read_bytes())
    cfg=load_env()
    assert cfg["LLM_MODEL"]==freeze["model"] and json.loads(SPEC.read_bytes())==freeze["spec"]
    out=ROOT/"outputs/research"/("demo2-message-controls-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    out.mkdir()
    def write(name,data):
        with (out/name).open("x",encoding="utf8") as f:
            json.dump(data,f,ensure_ascii=False,indent=2)
    write("freeze.json",dict(original=archive.name,original_digest=digest(freeze),model=cfg["LLM_MODEL"],
        control="notes are literal source cards, two groups in the same order, no reader. 4 new independent merges. Diagnostic, chosen after seeing schema failures.",
        unwrap="exact field names become items; no new values or refs"))
    rows=[]
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for cid,rep in freeze["order"]:
            c=next(c for c in freeze["spec"]["cases"] if c["id"]==cid)
            src={s:q for s,(_,q) in c["sources"].items()}
            p=dict(task=c["task"],fields=c["fields"],sources=src,
                   notes=[{s:src[s] for s in ids} for ids in [["S1","S2"],["S3","S4"]]])
            _,answer,rc=await invoke(client,cfg["LLM_MODEL"],messages(MERGE,p))
            old=json.loads((archive/f"{cid}.{rep}.json").read_bytes())
            assert old["case"]==cid and old["rep"]==rep
            results={**old["answers"],"cards":answer}
            rows.append(dict(case=cid,rep=rep,original_digest=digest(old),calls=len(old["calls"]),
                errors=old["errors"],predefined_credit=old["credit"],
                routes={k:{"strict":verdict(v,c),"rewrapped":verdict(rewrap(v,c),c)} for k,v in results.items()},
                tokens={**old["route_tokens"],"cards":rc.get("tokens")},
                card_receipt=rc,card_answer=answer))
            write(f"{cid}.{rep}.json",rows[-1])
    keys=("empty","A","B","AB","AB_shared","self","cards")
    report={}
    for k in keys:
        report[k]={s:sum(row["routes"].get(k,{}).get(s,{}).get("passed",False) for row in rows) for s in ("strict","rewrapped")}
        report[k]["tokens"]=sum(row["tokens"][k] for row in rows) if all(row["tokens"].get(k) is not None for row in rows) else None
    complete=[r for r in rows if r["predefined_credit"] is not None]
    summary=dict(n=len(rows),complete=len(complete),complete_rows=[(r["case"],r["rep"],r["predefined_credit"]) for r in complete],routes=report)
    write("summary.json",summary)
    print(out,summary,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    asyncio.run(run(parser.parse_args().archive))
