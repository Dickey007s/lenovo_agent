"""Paired intervention: when the reviewer sees the supplied working draft."""
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_equal_calls import CASES, assess, public_case
from .demo2_rework_study import write
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .demo2_split_exception import FINAL, messages
from .replay_demo2_manifest_v2 import ROOT

PROTOCOL = ROOT / "docs/research/DEMO2-BLIND-FIRST-PROTOCOL-20261122.md"
CHECK = FINAL + "先据原文提交逐字段的核对结果；如有工作稿，它不是依据。"
FINISH = FINAL + "据原文定稿。工作稿和第一步的核对结果都不是依据；对的保留，错的改正。"
ARMS = (("sound", "early"), ("error", "late"), ("sound", "late"), ("error", "early"))


def seed(case, variant, rename, condition):
    if condition not in {"sound", "error"}:
        raise ValueError(condition)
    items = {}
    for i, (field, opts) in enumerate(case["fields"].items()):
        value = opts[variant["values"][i]]
        if i == 0 and condition == "error":
            value = next(opt for opt in opts if opt not in {value, "待核对"})
        items[field] = dict(value=value, refs=[rename[k] for k in variant["required"][i]])
    return dict(items=items)


async def trial(call, case, variant, condition, when):
    task, body, annex, rename = public_case(case, variant)
    base = dict(task, sources=dict(sorted({**body, **annex}.items())))
    draft = seed(case, variant, rename, condition)
    if when not in {"early", "late"}:
        raise ValueError(when)
    _, note, rc1 = await call(messages(CHECK, dict(base, working_draft=draft) if when == "early" else base))
    score1 = assess(note, case, variant, rename)
    final, calls = None, [rc1]
    if score1["schema"]:
        sanitized = {c["field"]: dict(value=c["value"], refs=c["refs"]) for c in score1["cells"]}
        _, final, rc2 = await call(messages(FINISH, dict(base, working_draft=draft, check=sanitized)))
        calls.append(rc2)
    return dict(condition=condition, when=when, initial=assess(draft, case, variant, rename),
                first=score1, final=assess(final, case, variant, rename), calls=calls)


def summary(rows):
    idx = {(r["case"], r["variant"], r["condition"], r["when"]): r for r in rows}
    tasks = {(r["case"], r["variant"]) for r in rows}
    if not tasks or len(idx) != len(rows) or set(idx) != {(*t, *a) for t in tasks for a in ARMS}:
        raise ValueError("Missing or duplicate comparison")
    result = {}
    for cond in ("sound", "error"):
        arms = {}
        for when in ("early", "late"):
            group = [idx[(*t, cond, when)] for t in sorted(tasks)]
            receipts = [c for r in group for c in r["calls"]]
            arms[when] = dict(n=len(group), calls=len(receipts),
                tokens=sum(c.get("tokens") or 0 for c in receipts),
                missing_usage=sum(c.get("tokens") is None for c in receipts),
                first_pass=sum(r["first"]["deliverable"] for r in group),
                final_pass=sum(r["final"]["deliverable"] for r in group),
                invalid_final=sum(not r["final"]["schema"] for r in group),
                key_value_right=sum(r["final"]["schema"] and r["final"]["cells"][0]["value_ok"] for r in group),
                guesses=sum(c["guessed"] for r in group if r["final"]["schema"] for c in r["final"]["cells"]),
                false_stops=sum(c["false_stop"] for r in group if r["final"]["schema"] for c in r["final"]["cells"]))
        delta = [int(idx[(*t, cond, "late")]["final"]["deliverable"]) -
                 int(idx[(*t, cond, "early")]["final"]["deliverable"]) for t in tasks]
        result[cond] = dict(arms=arms, late_only=delta.count(1), early_only=delta.count(-1), ties=delta.count(0))
    return result


async def run():
    cfg = load_env()
    root = ROOT / "outputs/research" / ("demo2-blind-first-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True, exist_ok=False)
    spec = json.loads(CASES.read_bytes())
    write(root / "freeze.json", dict(model=cfg["LLM_MODEL"], temperature=0, max_tokens=1100,
          hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [PROTOCOL, Path(__file__), CASES]},
          prompts=[CHECK, FINISH], order=ARMS, design="rotate arm order by zero-based material variant index"))
    gate = asyncio.Semaphore(2)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/") + "/", timeout=45, trust_env=False,
            headers={"Authorization": "Bearer " + cfg["LLM_API_KEY"]}) as client:
        async def call(msg):
            return await invoke(client, cfg["LLM_MODEL"], msg)

        async def one(i, case, j, variant):
            async with gate:
                rows = []
                offset = i % len(ARMS)
                for cond, when in ARMS[offset:] + ARMS[:offset]:
                    r = dict(case=case["id"], variant=j, **await trial(call, case, variant, cond, when))
                    write(root / f"{case['id']}-{j}-{cond}-{when}.json", r)
                    rows.append(r)
                return rows
        runs = [(c, j, v) for c in spec["pairs"] for j, v in enumerate(c["variants"], 1)]
        groups = await asyncio.gather(*(one(i, *r) for i, r in enumerate(runs)))
    results = summary([r for group in groups for r in group])
    write(root / "summary.json", results)
    print(root, json.dumps(results), flush=True)


if __name__ == "__main__":
    asyncio.run(run())
