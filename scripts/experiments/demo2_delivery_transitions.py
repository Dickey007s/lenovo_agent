"""Replay paired first-delivery outcomes; no model access or new scoring."""

import argparse
import csv
import json
import sys
from pathlib import Path


def transitions(rows, baselines):
    cells = {}
    for row in rows:
        arm = row["arm"]
        if arm not in (*baselines, "isolated"):
            continue
        key = (row["case"], row["variant"])
        score = row["score"]["deliverable"]
        by_arm = cells.setdefault(key, {})
        if type(score) is not bool or arm in by_arm:
            raise ValueError(f"Invalid or duplicate observation: {key} {arm}")
        by_arm[arm] = score
    if not cells:
        raise ValueError("No observations")
    for (case, variant), arms in sorted(cells.items()):
        if set(arms) != {*baselines, "isolated"}:
            raise ValueError(f"Incomplete pairing: {case} {variant}")
        for base in baselines:
            before, after = arms[base], arms["isolated"]
            label = ("both_fail", "rescued", "spoiled", "both_pass")[2 * before + after]
            yield case, variant, base, label


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("equal_calls", type=Path, help="frozen equal-calls run directory")
    parser.add_argument("holdout", type=Path, help="frozen holdout run JSON")
    args = parser.parse_args()
    equal = [json.loads(f.read_bytes()) for f in sorted(args.equal_calls.glob("*.json"))
             if f.stem.rsplit("-", 1)[-1] in {"full_history", "serial", "isolated"}]
    holdout = json.loads(args.holdout.read_bytes())["rows"]
    report = []
    for family, rows, bases in [("equal_calls", equal, ("full_history", "serial")),
                                ("holdout", holdout, ("direct", "serial"))]:
        records = list(transitions(rows, bases))
        if len(records) != 6 * len(bases):
            raise ValueError(f"Expected six confirmed assignments in frozen {family} batch")
        report.extend((family, *r) for r in records)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("batch", "case", "variant", "baseline", "isolated_transition"))
    writer.writerows(report)


if __name__ == "__main__":
    main()
