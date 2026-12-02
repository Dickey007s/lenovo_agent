"""Summarize paired frozen deliveries without treating missing grades as zero."""

import argparse
import json
import random
from pathlib import Path
from statistics import fmean


def compare(left, right):
    tasks = [f"officeval_{i:03}" for i in range(1, 101)]
    pairs, missing = [], []
    for t in tasks:
        values = []
        for root in (left, right):
            f = root / "grader" / (t + ".json")
            if f.exists():
                v = json.loads(f.read_text(encoding="utf-8"))
                if v["normalized"] is not None:
                    r = json.loads((root / t / "result.json").read_text(encoding="utf-8"))
                    values.append((v["normalized"], v["execution"] == "submitted",
                                   bool(v.get("official", {}).get("dim1_pass")), r.get("route","self")))
        if len(values) == 2:
            a,b = values
            pairs.append(dict(task=t, single=a[0], policy=b[0], delta=b[0]-a[0], route=b[3],
                              single_file=a[1], policy_file=b[1], single_gate=a[2], policy_gate=b[2]))
        else:
            missing.append(t)
    result = dict(expected=100, paired=len(pairs), missing=missing, full_score_available=not missing)
    if pairs:
        deltas=[p["delta"] for p in pairs]
        rng=random.Random(20261123)
        estimates=sorted(100*fmean(rng.choices(deltas,k=len(deltas))) for _ in range(5000))
        result.update(single_pct=100*fmean(p["single"] for p in pairs),
                      policy_pct=100*fmean(p["policy"] for p in pairs), delta_pp=100*fmean(deltas),
                      paired_bootstrap_95pp=[estimates[124],estimates[4874]],
                      wins=sum(d>0 for d in deltas), ties=sum(d==0 for d in deltas), losses=sum(d<0 for d in deltas),
                      **{k:sum(p[k] for p in pairs) for k in ("single_file","policy_file","single_gate","policy_gate")},
                      delegated=sum(p["route"]=="delegated_after_stall" for p in pairs))
    return result, pairs


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for field in ("single","policy","output"):
        parser.add_argument(field,type=Path)
    a=parser.parse_args()
    result,pairs=compare(a.single,a.policy)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(dict(summary=result,pairs=pairs),f,ensure_ascii=False,indent=2)
    print(json.dumps({k:v for k,v in result.items() if k!="missing"}))
