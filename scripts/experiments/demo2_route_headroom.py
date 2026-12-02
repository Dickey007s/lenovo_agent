"""Retrospective coverage of frozen whole drafts, never an executable routing policy."""
import argparse
import json
from pathlib import Path

from .replay_demo2_manifest_v2 import digest


def analyze(rows, cases, baselines):
    arms = (*baselines, "isolated")
    expected = {(c["id"], v) for c in cases["pairs"] for v in range(1, len(c["variants"]) + 1)}
    by_task = {k: {} for k in expected}
    for r in rows:
        arm, key = r["arm"], (r["case"], r["variant"])
        if key not in expected or arm not in arms or arm in by_task[key]:
            raise ValueError(f"Unexpected or duplicate observation: {key}, {arm}")
        valid = r["score"]["deliverable"]
        tokens = [x.get("tokens") for x in r["calls"]]
        if type(valid) is not bool or not tokens or any(type(t) is not int or t < 0 for t in tokens):
            raise ValueError(f"Invalid quality or missing usage: {key}, {arm}")
        by_task[key][arm] = dict(passed=valid, tokens=sum(tokens))
    entries = []
    for (case, v), measures in sorted(by_task.items()):
        if set(measures) != set(arms):
            raise ValueError(f"Incomplete pairing: {case}, {v}")
        admissible = [measures[a]["tokens"] for a in baselines if measures[a]["passed"]]
        base = min(admissible, default=None)
        iso = measures["isolated"]["tokens"] if measures["isolated"]["passed"] else None
        floor = min([*admissible, iso] if iso is not None else admissible, default=None)
        entries.append(dict(case=case, variant=v, routes=measures, baseline_floor=base, all_floor=floor,
                            isolation_only_without_cap=base is None and iso is not None,
                            budget_window=([iso, base] if iso is not None and (base is None or iso < base) else None)))
    # All nonnegative integer caps: between successive successful cost thresholds coverage is constant.
    thresholds = sorted({0} | {r[k] for r in entries for k in ("baseline_floor", "all_floor") if r[k] is not None})
    frontier = []
    for i, cap in enumerate(thresholds):
        def covered(k):
            return sum(r[k] is not None and r[k] <= cap for r in entries)
        frontier.append(dict(from_inclusive=cap, to_exclusive=thresholds[i+1] if i+1 < len(thresholds) else None,
                             without_isolation=covered("baseline_floor"), with_isolation=covered("all_floor")))
    return dict(n=len(entries), baselines=list(baselines), entries=entries, common_per_todo_cap=frontier)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("equal_run", "holdout_run", "new_report"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    def read(path):
        return json.loads(path.read_bytes())
    here = Path(__file__).parent
    e, h = [read(here / n) for n in ("demo2_equal_calls_cases.json", "demo2_rework_holdout.json")]
    freeze, holdout = read(args.equal_run / "freeze.json"), read(args.holdout_run)
    if freeze["case_digest"] != digest(e) or holdout["manifest_digest"] != digest(h):
        raise ValueError("Manifest mismatch")
    equal = [read(f) for f in sorted(args.equal_run.glob("*.json"))
             if f.stem.rsplit("-", 1)[-1] in {"full_history", "serial", "isolated", "direct"}]
    revisions = {(r["case"], r["variant"]): r for r in equal if r["arm"] == "full_history"}
    for first in (r for r in equal if r["arm"] == "direct"):
        full = revisions.get((first["case"], first["variant"]))
        if not full or len(first["calls"]) != 1 or first["calls"] != full["calls"][:1]:
            raise ValueError("First draft does not share its full-history call receipt")
    result = dict(scope="retrospective_complete_drafts_not_online_routing",
                  equal_input=args.equal_run.name, holdout_input=args.holdout_run.name,
                  equal_calls=analyze([r for r in equal if r["arm"] != "direct"], e, ("full_history", "serial")),
                  equal_including_direct=analyze(equal, e, ("direct", "full_history", "serial")),
                  holdout=analyze(holdout["rows"], h, ("direct", "serial")))
    with args.new_report.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main()
