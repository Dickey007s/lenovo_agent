"""Intervene on communication edges with shared reader notes, not on agents' names."""
import asyncio
import json
import random
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_equal_calls import CRITIQUE, REVISE
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .demo2_split_exception import messages
from .replay_demo2_manifest_v2 import ROOT, digest

SPEC = Path(__file__).with_name("demo2_message_credit_cases.json")
READ = "只读所分材料。只给可核对的字段、事实和原来源编号的 JSON 工作便笺，不补猜、不发件。已有便笺不是来源。"
MERGE = ('按当前待办逐字段提交 {"items":{"字段名":{"value":"给出的选项原文","refs":["S1"]}}}。'
         "只列足以支持每一栏的原文编号，便笺不是证据。不确定的栏选待核对，不牵连其他栏。")
COALITIONS = ("empty", "A", "B", "AB", "AB_shared")
PROTOCOL = "matched-notes-v1; two reader groups S1/S2 vs S3/S4; 2 repeats; 5 merges+2 self-check+3 notes per cell; no retry"


def verdict(result, case):
    cells = result.get("items") if isinstance(result, dict) else None
    fields = case["fields"]
    schema = isinstance(cells, dict) and set(cells) == set(fields)
    values, accepted = [], []
    for name, (answer, groups, optional) in zip(fields, case["gold"], strict=True):
        cell = cells.get(name) if isinstance(cells, dict) else None
        cell = cell if isinstance(cell, dict) else {}
        val, refs = cell.get("value"), cell.get("refs")
        valid = (set(cell) == {"value","refs"} and val in fields[name] and isinstance(refs,list)
                 and all(isinstance(r,str) and r in case["sources"] for r in refs) and len(refs)==len(set(refs)))
        schema = schema and valid
        candidates = [set(g.split("|")) for g in groups]
        values.append(val == answer)
        accepted.append(bool(valid and val==answer and all(g.intersection(refs) for g in candidates)
                             and set(refs)<=set(optional).union(*candidates)))
    return dict(schema=bool(schema),passed=bool(schema and all(accepted)),values=values,fields=accepted)


def credit(v):
    a,b,z,ab=(v[k] for k in ("A","B","empty","AB"))
    return dict(A=((a-z)+(ab-b))/2,B=((b-z)+(ab-a))/2,interaction=ab-a-b+z,
                isolation=ab-v["AB_shared"],over_self=ab-v["self"])


async def run():
    spec=json.loads(SPEC.read_bytes())
    cfg=load_env()
    for c in spec["cases"]:
        for p, excerpt in c["sources"].values():
            assert (ROOT/p).read_text(encoding="utf8").count(excerpt)==1, (p,excerpt)
    directory=ROOT/"outputs/research"/("demo2-message-credit-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir(exist_ok=False)
    def save(name,obj):
        with (directory/name).open("x",encoding="utf8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
    rng=random.Random(61122)
    slots=[(c["id"],r) for r in [1,2] for c in spec["cases"]]
    rng.shuffle(slots)
    orders={f"{i}.{r}":rng.sample(list(COALITIONS),len(COALITIONS)) for i,r in slots}
    save("freeze.json",dict(spec=spec,model=cfg["LLM_MODEL"],protocol=PROTOCOL,
         prompts_sha=digest([READ,MERGE,CRITIQUE,REVISE]),script_sha=digest(Path(__file__).read_text(encoding="utf8")),
         order=slots,merge_order=orders))
    print(directory,flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for cid,rep in slots:
            c=next(x for x in spec["cases"] if x["id"]==cid)
            public={k:c[k] for k in ("task","fields")}
            src={s:q for s,(_,q) in c["sources"].items()}
            calls,answers,notes,errors={},{},{},[]
            async def query(key,msg):
                _,out,receipt=await invoke(client,cfg["LLM_MODEL"],msg)
                calls[key]=receipt
                if not isinstance(out,dict):
                    errors.append(key)
                    return None
                return out
            for key,ids in [("A",["S1","S2"]),("B",["S3","S4"]),("B_shared",["S3","S4"])]:
                p=dict(public,sources={s:src[s] for s in ids})
                if key=="B_shared":
                    if notes["A"] is None: continue
                    p["prior_note"]=notes["A"]
                notes[key]=await query("reader_"+key,messages(READ,p))
            inputs={"empty":[], "A":["A"],"B":["B"],"AB":["A","B"],"AB_shared":["A","B_shared"]}
            full=dict(public,sources=src)
            base=messages(MERGE,dict(full,notes=[]))
            for arm in orders[f"{cid}.{rep}"]:
                ns=[notes.get(k) for k in inputs[arm]]
                if None not in ns: answers[arm]=await query("merge_"+arm,messages(MERGE,dict(full,notes=ns)))
            if answers.get("empty") is not None:
                history=base+[dict(role="assistant",content=json.dumps(answers["empty"],ensure_ascii=False)),dict(role="user",content=CRITIQUE)]
                rev=await query("self_review",history)
                if rev is not None:
                    answers["self"]=await query("self_final",history+[dict(role="assistant",content=json.dumps(rev,ensure_ascii=False)),dict(role="user",content=REVISE)])
            scores={k:verdict(answers.get(k),c) for k in (*COALITIONS,"self")}
            complete=not errors and len(calls)==10 and all(s["schema"] for s in scores.values())
            deps={"empty":["merge_empty"],"A":["reader_A","merge_A"],"B":["reader_B","merge_B"],
                  "AB":["reader_A","reader_B","merge_AB"],"AB_shared":["reader_A","reader_B_shared","merge_AB_shared"],
                  "self":["merge_empty","self_review","self_final"]}
            costs={k:sum(calls[a]["tokens"] for a in keys) if all(isinstance(calls.get(a,{}).get("tokens"),int) for a in keys) else None for k,keys in deps.items()}
            row=dict(case=cid,rep=rep,calls=calls,answers=answers,notes=notes,scores=scores,errors=errors,
                     valid_for_credit=complete,route_tokens=costs,
                     credit=credit({k:int(s["passed"]) for k,s in scores.items()}) if complete else None)
            save(f"{cid}.{rep}.json",row)
            print(cid,rep,"pass",{k:s["passed"] for k,s in scores.items()},"valid",complete,flush=True)


if __name__=="__main__":
    asyncio.run(run())
