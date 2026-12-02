"""Deterministic stratified sampler for unseen HOLDOUT20 panel (strictly disjoint from FIX20).

Balances across the 7 official OmegaUse-OfficeVal domains and human-labor-time buckets,
using a fixed random seed (20261126) for 100% reproducibility and zero cherry-picking.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/experiments"))
from officeval_dcera.runner import FIXED20  # noqa: E402

DATA = REPO / "outputs/ov-full-data/tasks"


def main() -> None:
    rng = random.Random(20261126)
    fix20 = set(FIXED20)
    pool = []
    for i in range(1, 101):
        tid = f"officeval_{i:03d}"
        if tid in fix20:
            continue
        t = json.loads((DATA / f"{tid}.json").read_text(encoding="utf-8"))
        pool.append(t)

    # Group by domain and allocate proportionally to the 80-task remaining pool (total = 20)
    by_domain: dict[str, list[dict]] = {}
    for t in pool:
        by_domain.setdefault(t["domain"], []).append(t)

    selected: list[dict] = []
    # Sort each domain by human_labor_time and pick evenly spaced stratified representatives (with seeded jitter)
    quotas: dict[str, int] = {}
    dom_order = sorted(by_domain, key=lambda d: (-len(by_domain[d]), d))
    for d in dom_order:
        q = max(1, round(len(by_domain[d]) / len(pool) * 20))
        quotas[d] = q
    # Adjust quotas to sum to exactly 20
    while sum(quotas.values()) > 20:
        largest = max(quotas, key=lambda d: (quotas[d], len(by_domain[d])))
        quotas[largest] -= 1
    while sum(quotas.values()) < 20:
        largest = max(quotas, key=lambda d: len(by_domain[d]) - quotas[d])
        quotas[largest] += 1

    for d in dom_order:
        items = sorted(by_domain[d], key=lambda x: (x["human_labor_time"], x["id"]))
        q = quotas[d]
        step = len(items) / q
        for k in range(q):
            lo = int(k * step)
            hi = max(lo + 1, int((k + 1) * step))
            pick = rng.choice(items[lo:hi])
            selected.append(pick)

    selected = sorted(selected, key=lambda x: x["id"])
    ids = [x["id"] for x in selected]
    assert len(ids) == 20 and len(set(ids)) == 20 and not (set(ids) & fix20)

    hrs = [x["human_labor_time"] / 60.0 for x in selected]
    usd = [x["task_price_proxy"] * 0.14609 for x in selected]
    out = {
        "seed": 20261126,
        "count": len(ids),
        "tasks": ids,
        "mean_labor_hours": round(sum(hrs) / len(hrs), 2),
        "median_labor_hours": round(sorted(hrs)[len(hrs) // 2], 2),
        "mean_price_usd": round(sum(usd) / len(usd), 2),
        "domains": dict(Counter(x["domain"] for x in selected)),
        "intents": dict(Counter(x["operation_intent"] for x in selected)),
    }
    dest = REPO / "outputs/officeval-holdout20-manifest-20261126.json"
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
