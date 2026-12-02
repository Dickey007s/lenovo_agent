"""Precommit a shadow evidence-transition router and intervene on reader placement."""
import asyncio
import hashlib
import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_message_credit import READ, CRITIQUE, REVISE, ROOT, digest, invoke, load_env, messages, verdict
from .demo2_public_graph_holdout import MERGE

SPEC = Path(__file__).with_suffix(".json")
PATHS = {"CC": ("CC",), "NC": ("A","NC"), "CN": ("B","CN"), "NN": ("A","B","NN"),
         "serial": ("A","shared","serial"), "self": ("CC","critic","self")}
CAP = 16000


def packet(raw, date):
    active = False
    rows = {}
    for i, line in enumerate(raw.splitlines(), 1):
        if line.startswith("## "):
            active = line.strip() == "## " + date
        if active and line.strip():
            rows[f"{date[5:7]}:{i}"] = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line.strip())
    if not rows or list(rows.values())[0] != "## " + date:
        raise ValueError(date)
    return {"date":date,"rows":rows}


def choose(entities, packets):
    """Match subjects across dated records; ask a reader to verify the new disposition."""
    earlier = re.compile(r"\b(no|potential|considering|proposed|proposal|possible|defer\w*)\b", re.I)
    later = re.compile(r"\b(released|approved|accepted|proceeding|decided|rolled back)\b", re.I)
    if len(packets) != 2 or packets[0]["date"] >= packets[1]["date"]:
        raise ValueError("two increasing dates required")
    hits = []
    for term in entities:
        match = re.compile(r"(?<!\w)"+re.escape(term)+r"(?!\w)", re.I)
        ids = [[key for key,line in p["rows"].items() if match.search(line) and state.search(line)]
               for p,state in zip(packets,[earlier,later],strict=True)]
        if all(ids):
            hits.append({"term":term,"older":ids[0],"newer":ids[1]})
    return {"graph":"CN" if hits else "CC","witnesses":hits}


def score(answer, t, sources):
    s=verdict(answer,dict(t,sources=sources))
    cells=answer.get("items") if isinstance(answer,dict) else None
    # Broken wrappers are not evidence of an error-free disposition.
    risk=None if not s["schema"] else any(cells[k]["value"]==v for k,v in t["critical"])
    return {**s,"critical":risk}


def save(path, obj):
    with path.open("x",encoding="utf8") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)


async def run():
    spec=json.loads(SPEC.read_bytes())
    cfg=load_env()
    directory=ROOT/"outputs/research"/("demo2-transition-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir()
    dates=sorted({date for pair in spec["pairs"].values() for date in pair})
    sources, hashes={},{}
    async with httpx.AsyncClient(timeout=25,follow_redirects=True) as c:
        for month in sorted({d[:7] for d in dates}):
            url=f'https://raw.githubusercontent.com/python/steering-council/{spec["revision"]}/updates/{month}-steering-council-update.md'
            resp=await c.get(url)
            resp.raise_for_status()
            hashes[month]=hashlib.sha256(resp.content).hexdigest()
            for date in dates:
                if date.startswith(month):
                    sources[date]=packet(resp.content.decode("utf8"),date)
    tasks=spec["tasks"][:]
    rng=random.Random(19293)
    rng.shuffle(tasks)
    decisions={}
    for t in tasks:
        pp=[sources[d] for d in spec["pairs"][t["pair"]]]
        lookup={k:v for p in pp for k,v in p["rows"].items()}
        for _,gs,opts in t["gold"]:
            assert (set(opts)|set(gs))<=lookup.keys()
        decisions[t["id"]]=choose(t["entities"],pp)
    orders={t["id"]:rng.sample(list(PATHS),len(PATHS)) for t in tasks}
    save(directory/"freeze.json",dict(spec=spec,decisions=decisions,orders=orders,dates=dates,source_hashes=hashes,
         packet_digest=digest(sources),code=digest(Path(__file__).read_text(encoding="utf8")),prompts=digest([READ,MERGE,CRITIQUE,REVISE]),
         model=cfg["LLM_MODEL"],cap=CAP,case_order=[t["id"] for t in tasks],scope="shadow proposal, not calibrated deployment; whole selected meeting dates; researcher annotated; one draw each, no retry"))
    print(directory,flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=55,trust_env=False,
             headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def evaluate(t):
            pp=[sources[d] for d in spec["pairs"][t["pair"]]]
            public={k:t[k] for k in ("task","fields")}
            calls={}
            async def q(k,msg):
                _,v,rc=await invoke(client,cfg["LLM_MODEL"],msg)
                calls[k]=rc
                return v if isinstance(v,dict) else None
            notes={}
            for k,p in zip(("A","B"),pp,strict=True):
                notes[k]=await q(k,messages(READ,dict(public,sources=p)))
            if notes["A"] is not None:
                notes["shared"]=await q("shared",messages(READ,dict(public,sources=pp[1],prior_note=notes["A"])))
            def merge(ns): return messages(MERGE,dict(public,source_packets=pp,notes=ns))
            answers={}
            for arm in orders[t["id"]]:
                if arm=="self": continue
                ns=[notes.get(k) for k in PATHS[arm][:-1]]
                answers[arm]=await q(arm,merge(ns)) if None not in ns else None
            answers["self"]=None
            if answers["CC"] is not None:
                history=merge([])+[dict(role="assistant",content=json.dumps(answers["CC"],ensure_ascii=False)),dict(role="user",content=CRITIQUE)]
                critic=await q("critic",history)
                if critic is not None:
                    answers["self"]=await q("self",history+[dict(role="assistant",content=json.dumps(critic,ensure_ascii=False)),dict(role="user",content=REVISE)])
            lookup={k:v for p in pp for k,v in p["rows"].items()}
            results={}
            for arm,keys in PATHS.items():
                s=score(answers.get(arm),t,lookup)
                r=[calls.get(k,{}) for k in keys]
                tokens=sum(v.get("tokens") or 0 for v in r)
                metered=all(type(v.get("tokens")) is int and v["tokens"]>0 and not v.get("error") for v in r)
                results[arm]=dict(**s,eligible=metered and tokens<=CAP,tokens=tokens,delivered=s["passed"] and metered and tokens<=CAP)
            save(directory/(t["id"]+".json"),dict(id=t["id"],answers=answers,calls=calls,results=results))
            print(t["id"],{g:v["delivered"] for g,v in results.items()},flush=True)
        # Keep at most two independent tasks in flight; no retry or replacement.
        for i in range(0,len(tasks),2):
            await asyncio.gather(*(evaluate(t) for t in tasks[i:i+2]))


if __name__=="__main__":
    asyncio.run(run())
