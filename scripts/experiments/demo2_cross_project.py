"""Frozen within-task source-ID interference probe; no production routing changes."""
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path

import httpx

from . import demo2_equal_calls as base
from . import demo2_review_quality as provider
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

CASES = Path(__file__).with_name("demo2_cross_project_cases.json")
PROTOCOL = ROOT / "docs/research/DEMO2-CROSS-PROJECT-PROTOCOL-20261122.md"
NOTE = "仅引用支持目标项目当前字段的来源；其他项目不是本项目的例外或排除依据，不要引用。"


def inputs(c, condition):
    def render(section):
        return {key: value.format(other=c[condition]) for key, value in c[section].items()}
    return dict(task=c["task"] + NOTE, fields=c["fields"]), render("body"), render("annex")


def grade(out, c):
    keys = c["body"].keys() | c["annex"].keys()
    score = base.assess(out, c, dict(values=c["values"], required=c["required"],
                                     optional=[[] for _ in c["fields"]]), {k: k for k in keys})
    foreign = set(c["other_refs"])
    hits = sorted({r for cell in score["cells"] for r in cell["refs"] or [] if r in foreign})
    return dict(**score, foreign_refs=hits, crossed=bool(hits) if score["schema"] else None)


def summarize(rows, cases):
    expected = {(c["id"], v, a) for c in cases for v in ("far","near") for a in (*base.ARMS,"direct")}
    ix = {(r["case"],r["condition"],r["arm"]):r["score"] for r in rows}
    if set(ix) != expected or len(rows) != len(ix):
        raise ValueError("missing or duplicate paired result")
    counts, pairs = {}, []
    for a in (*base.ARMS,"direct"):
        counts[a] = {}
        for v in ("far","near"):
            scores = [ix[c["id"],v,a] for c in cases]
            counts[a][v] = dict(n=len(scores), invalid=sum(not s["schema"] for s in scores),
                                crossed=sum(s["crossed"] is True for s in scores),
                                passed=sum(s["deliverable"] for s in scores))
    for c in cases:
        delta = {}
        for a in (*base.ARMS,"direct"):
            far,near = [ix[c["id"],v,a]["crossed"] for v in ("far","near")]
            delta[a] = None if None in (far,near) else int(near)-int(far)
        pairs.append(dict(case=c["id"],near_minus_far=delta))
    return dict(counts=counts, pairs=pairs)


async def run():
    cfg, cases = load_env(), json.loads(CASES.read_bytes())
    root = ROOT/"outputs/research"/("demo2-cross-project-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True, exist_ok=False)
    def write(name, value):
        with (root/name).open("x", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
    orders = list(permutations(base.ARMS))
    write("freeze.json", dict(cases=cases, orders=orders, model=cfg["LLM_MODEL"],
          sha={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
               (Path(__file__),Path(base.__file__),Path(provider.__file__),PROTOCOL,CASES)},
          prompts=digest([base.READ,base.FINAL,base.CRITIQUE,base.REVISE,NOTE])))
    print(root, flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                                headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def call(msg):
            return await provider.invoke(client,cfg["LLM_MODEL"],msg)
        async def family(i,c):
            rows = []
            for j,v in enumerate(("near","far") if i%2 else ("far","near")):
                for arm in orders[2*i+j]:
                    out,rc,first = await base.run_arm(call,arm,*inputs(c,v))
                    for a,o,calls in [(arm,out,rc)] + ([("direct",*first)] if first else []):
                        row = dict(case=c["id"], condition=v, arm=a, calls=calls, score=grade(o,c))
                        write(f"{i+1}-{v}-{a}.json", row)
                        rows.append(row)
                print(c["id"], v, flush=True)
            return rows
        groups = await asyncio.gather(*(family(i,c) for i,c in enumerate(cases)))
    result = summarize([r for group in groups for r in group],cases)
    write("summary.json",result)
    print(json.dumps(result,ensure_ascii=False),flush=True)


if __name__ == "__main__":
    asyncio.run(run())
