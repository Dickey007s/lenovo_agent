"""Paired full-history self-refinement versus sequential or isolated source readers."""
import argparse
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path

import httpx

from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .demo2_split_exception import FINAL, READ, messages
from .replay_demo2_manifest_v2 import ROOT, digest

CASES = Path(__file__).with_name("demo2_equal_calls_cases.json")
PROTOCOL = ROOT / "docs/research/DEMO2-EQUAL-CALLS-PROTOCOL-20261121.md"
CRITIQUE = "逐字段核对草稿和资料；记录具体的错值、漏引、无关引用、应局部暂停或误暂停的地方。只返回简短的公开核对意见 JSON。不改资料。"
REVISE = "据原始任务、原始资料和本次核对意见，提交完整交付稿。核对意见不能代替原文；原稿正确则保留。"
ARMS = ("full_history", "serial", "isolated")


def public_case(case, variant):
    # ID roles and presentation order are identical between routes and counterfactual twins.
    keys = ("S1", "S2", "S3", "S4", "S5")
    order = sorted(keys, key=lambda k: digest([case["id"], k]))
    rename = dict(zip(keys, order, strict=True))
    def mapped(s):
        return dict(sorted((rename[k], v) for k,v in s.items()))
    body = mapped(case["body"])
    annex = mapped({**case["annex"], "S4":variant["line"]})
    return dict(task=case["task"], fields=case["fields"]), body, annex, rename


def assess(out, case, variant, rename):
    fields = case["fields"]
    items = out.get("items") if isinstance(out, dict) else None
    schema = isinstance(items, dict) and set(items) == set(fields)
    cells = []
    for i,(name,opts) in enumerate(fields.items()):
        cell = items.get(name) if isinstance(items,dict) else None
        cell = cell if isinstance(cell,dict) else {}
        val,refs = cell.get("value"),cell.get("refs")
        valid = set(cell) == {"value","refs"} and val in opts and isinstance(refs,list) and all(
            isinstance(r,str) and r in rename.values() for r in refs)
        schema = schema and valid
        expected = opts[variant["values"][i]]
        need, optional = [{rename[k] for k in variant[t][i]} for t in ("required","optional")]
        cells.append(dict(field=name, valid=valid, value=val if val in opts else None,
            refs=refs if valid else None, value_ok=val==expected, refs_ok=valid and
            len(refs)==len(set(refs)) and need<=set(refs)<=need|optional,
            must_stop=expected=="待核对", guessed=val in opts and val!="待核对" and expected=="待核对",
            false_stop=val=="待核对" and expected!="待核对"))
    return dict(schema=schema, deliverable=schema and all(c["value_ok"] and c["refs_ok"] for c in cells), cells=cells)


async def run_arm(call, arm, task, body, annex, *, final_prompt=FINAL, reader_prompt=READ):
    receipts = []
    async def step(stage,msg):
        _, out, receipt = await call(msg)
        return out, dict(stage=stage,**receipt)
    full = dict(task, sources=dict(sorted({**body,**annex}.items())))
    base = messages(final_prompt,full)
    if arm == "full_history":
        draft, a = await step("draft",base)
        if not isinstance(draft,dict):
            return None,[a],(draft,[a])
        history = base + [{"role":"assistant","content":json.dumps(draft,ensure_ascii=False)},
                          {"role":"user","content":CRITIQUE}]
        critique, b = await step("critique",history)
        if not isinstance(critique,dict):
            return None,[a,b],(draft,[a])
        out,c = await step("revision",history + [
            {"role":"assistant","content":json.dumps(critique,ensure_ascii=False)},
            {"role":"user","content":REVISE}])
        return out,[a,b,c],(draft,[a])
    if arm not in {"serial","isolated"}:
        raise ValueError(arm)
    async def reader(stage, src, prior=None):
        q = dict(task,sources=src)
        if prior is not None:
            q["prior_note"] = prior
        return await step(stage,messages(reader_prompt,q))
    if arm=="serial":
        a,ra = await reader("body",body)
        if not isinstance(a,dict):
            return None,[ra],None
        b,rb = await reader("annex",annex,a)
    else:
        (a,ra),(b,rb) = await asyncio.gather(reader("body",body),reader("annex",annex))
    receipts.extend((ra,rb))
    if not all(isinstance(x,dict) for x in (a,b)):
        return None,receipts,None
    out,rc = await step("merge",messages(final_prompt,dict(full,notes=[a,b])))
    return out,[*receipts,rc],None


def summarize(rows):
    index = {(r["case"],r["variant"],r["arm"]):r for r in rows}
    keys = sorted({(r["case"],r["variant"]) for r in rows})
    if not keys or len(index)!=len(rows) or len(index)!=4*len(keys):
        raise ValueError("Incomplete or duplicate paired outcomes")
    totals, pairs = {}, {}
    for arm in ("direct",*ARMS):
        group = [index[c,v,arm] for c,v in keys]
        cells = [s for r in group for s in r["score"]["cells"]]
        calls = [x for r in group for x in r["calls"]]
        totals[arm] = dict(n=len(group),passed=sum(r["score"]["deliverable"] for r in group),
            all_values=sum(r["score"]["schema"] and all(v["value_ok"] for v in r["score"]["cells"]) for r in group),
            invalid=sum(not r["score"]["schema"] for r in group), required_stops=sum(c["must_stop"] for c in cells),
            guesses=sum(c["guessed"] for c in cells), false_stops=sum(c["false_stop"] for c in cells),
            stable_field_passed=sum(r["score"]["cells"][1]["value_ok"] and r["score"]["cells"][1]["refs_ok"] for r in group),
            calls=len(calls),tokens=sum(c.get("tokens") or 0 for c in calls),missing_usage=sum(c.get("tokens") is None for c in calls))
        if arm != "isolated":
            delta=[int(index[c,v,"isolated"]["score"]["deliverable"])-int(index[c,v,arm]["score"]["deliverable"]) for c,v in keys]
            pairs[arm] = dict(rescued=delta.count(1),lost=delta.count(-1),ties=delta.count(0),net=sum(delta))
    return dict(totals=totals,isolated_vs=pairs)


async def run():
    cfg = load_env()
    spec = json.loads(CASES.read_bytes())
    root = ROOT/"outputs/research"/("demo2-equal-calls-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True,exist_ok=False)
    def write(name, value):
        with (root/name).open("x",encoding="utf-8") as f:
            json.dump(value,f,ensure_ascii=False,indent=2)
    orders = list(permutations(ARMS))
    write("freeze.json",dict(case_digest=digest(spec),protocol_sha=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        runner_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),model=cfg["LLM_MODEL"],
        prompts=digest([READ,FINAL,CRITIQUE,REVISE]),orders=orders))
    rows = []
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def call(msg):
            return await invoke(client,cfg["LLM_MODEL"],msg)
        for i,c in enumerate(spec["pairs"]):
            for v,g in enumerate(c["variants"]):
                task,body,annex,rename=public_case(c,g)
                for arm in orders[2*i+v]:
                    out,receipts,nested=await run_arm(call,arm,task,body,annex)
                    for label,o,rc in [(arm,out,receipts)]+([("direct",*nested)] if nested else []):
                        row=dict(case=c["id"],variant=v+1,arm=label,calls=rc,score=assess(o,c,g,rename))
                        rows.append(row)
                        write(f"{c['id']}-{v+1}-{label}.json",row)
                        print(c["id"],v+1,label,row["score"]["deliverable"],flush=True)
    result=summarize(rows)
    write("summary.json",result)
    print(root, result, flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    asyncio.run(run())
