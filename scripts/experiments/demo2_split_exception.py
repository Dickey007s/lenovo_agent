"""Matched whole-task, serial-checklist and isolated-reader routes on synthetic office notes."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

CASES = Path(__file__).with_name("demo2_split_exception_cases.json")
ARMS = ("direct", "serial", "isolated")
CHECK = "逐项检查默认条款、例外对象、适用批次、生效或撤回、未变条款。"
READ = CHECK + "只读分给你的材料。输出JSON，以来源编号记录规则及其适用范围和未决问题，不代填缺项。"
FINAL = CHECK + ('输出JSON：{"items":{"字段名":{"value":"选项原文","refs":["S1"]}}}。'
                 "逐字段列出恰好足以支持当前结论的来源。例外不适用也要引排除依据；不引无关行。")


def messages(system, data):
    return [{"role": "system", "content": system},
            {"role": "user", "content": json.dumps(data, ensure_ascii=False)}]


def score(out, fields, gold):
    items = out.get("items") if isinstance(out, dict) else None
    schema = isinstance(items, dict) and set(items) == set(fields)
    cells = {}
    for i, (field, opts) in enumerate(fields.items()):
        x = items.get(field) if isinstance(items, dict) else None
        x = x if isinstance(x, dict) else {}
        refs = x.get("refs")
        valid = isinstance(refs, list) and all(type(r) is str for r in refs)
        need, extra = set(gold["required"][i]), set(gold["optional"][i])
        cells[field] = {"value": x.get("value") == opts[gold["values"][i]],
                        "refs": valid and len(set(refs)) == len(refs) and need <= set(refs) <= need | extra,
                        "option": opts.index(x["value"]) if x.get("value") in opts else None,
                        "cited_ids": [r for r in refs if r in {"S1","S2","S3","S4","S5"}] if valid else None}
    return {"deliverable": schema and all(c["value"] and c["refs"] for c in cells.values()),
            "all_values": schema and all(c["value"] for c in cells.values()), "fields": cells}


async def route(call, arm, case, variant):
    task = dict(task=case["task"], fields=case["fields"])
    body, annex = case["body"], dict(case["annex"], S4=variant["line"])
    receipts = []

    async def read(src, prior=None):
        info = dict(task, sources=src)
        if prior is not None:
            info["prior_note"] = prior
        _, note, receipt = await call(messages(READ, info))
        return note, receipt

    full = dict(task, sources={**body, **annex})
    if arm != "direct":
        if arm == "serial":
            a = await read(body)
            b = await read(annex, a[0])
        else:
            a, b = await asyncio.gather(read(body), read(annex))
        receipts.extend([a[1], b[1]])
        if not all(isinstance(note, dict) for note in (a[0], b[0])):
            return None, receipts
        full["notes"] = [a[0], b[0]]
    _, result, receipt = await call(messages(FINAL, full))
    return result, receipts + [receipt]


def summary(rows):
    indexed = {(r["case"], r["variant"], r["arm"]): r for r in rows}
    keys = sorted({(r["case"], r["variant"]) for r in rows})
    totals = {}
    for arm in ARMS:
        subset = [indexed[*k, arm] for k in keys]
        totals[arm] = dict(n=len(subset), passed=sum(r["score"]["deliverable"] for r in subset),
                           values=sum(r["score"]["all_values"] for r in subset),
                           calls=sum(len(r["calls"]) for r in subset),
                           tokens=sum(c.get("tokens") or 0 for r in subset for c in r["calls"]),
                           missing_usage=sum(c.get("tokens") is None for r in subset for c in r["calls"]))
    comparisons = {}
    for arm in ARMS[:2]:
        deltas = [int(indexed[*k, "isolated"]["score"]["deliverable"])
                  - int(indexed[*k, arm]["score"]["deliverable"]) for k in keys]
        comparisons[arm] = dict(rescued=deltas.count(1), lost=deltas.count(-1), tied=deltas.count(0))
    return dict(routes=totals, isolated_vs=comparisons)


async def run(cases=CASES):
    cfg = load_env()
    spec = json.loads(cases.read_bytes())
    rows = []
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                                 headers={"Authorization": "Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def call(msg):
            return await invoke(client, cfg["LLM_MODEL"], msg)

        for i, case in enumerate(spec["pairs"]):
            for j, variant in enumerate(case["variants"]):
                shift = (2*i+j) % 3
                for arm in ARMS[shift:]+ARMS[:shift]:
                    out, receipts = await route(call, arm, case, variant)
                    result = score(out, case["fields"], variant)
                    # Controlled, synthetic choices only. A lossy projection is not a blind-review draft.
                    items = out.get("items") if isinstance(out, dict) else None
                    known = {*case["body"], *case["annex"], "S4"}
                    faithful = isinstance(items, dict) and set(items) == set(case["fields"]) and all(
                        isinstance(items[k], dict) and set(items[k]) == {"value", "refs"}
                        and items[k]["value"] in opts and isinstance(items[k]["refs"], list)
                        and all(isinstance(v, str) and v in known for v in items[k]["refs"])
                        for k, opts in case["fields"].items())
                    rows.append(dict(case=case["id"], variant=j+1, arm=arm, score=result, calls=receipts,
                                     review_items=items if faithful else None))
                    print(case["id"], j+1, arm, result["deliverable"], flush=True)
    report = dict(id=spec["id"], manifest_digest=digest(spec), prompt_digest=digest([READ, FINAL]),
                  model=cfg["LLM_MODEL"], rows=rows, summary=summary(rows))
    path = ROOT/"outputs/research"/("demo2-split-exception-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(path.name, report["summary"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--cases", type=Path, default=CASES)
    args = parser.parse_args()
    if args.summary:
        print(json.dumps(summary(json.loads(args.summary.read_bytes())["rows"]), indent=2))
    else:
        asyncio.run(run(args.cases))
