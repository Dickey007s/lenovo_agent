"""Score complete route triplets, retaining failures and separating quality from cost."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from .replay_demo2_manifest_v2 import ROUTES


def summarize(rows):
    blocks = defaultdict(dict)
    for r in rows:
        key = r["case"], r.get("repeat", 1)
        if r["route"] not in ROUTES or r["route"] in blocks[key]:
            raise ValueError(f"unexpected or duplicate route in {key}")
        blocks[key][r["route"]] = r
    reports = {}
    for (case, _), block in blocks.items():
        if set(block) != set(ROUTES):
            raise ValueError(f"incomplete triplet: {case}")
        family = case.split("_", 1)[0]
        bucket = reports.setdefault(family, [])
        bucket.append(block)
    summary = {}
    for family, paired in reports.items():
        routes = {}
        for route in ROUTES:
            runs = [p[route] for p in paired]
            def complete(r, dimension):
                checks = r.get("checks", {})
                expected = {"minimum_amount", "qualified_amount" if family == "dependent" else "total_amount"}
                return checks.keys() == expected and all(v[dimension] for v in checks.values())
            tokens = [c.get("tokens") for r in runs for c in r["calls"]]
            routes[route] = dict(attempts=len(runs), usable=sum(r["passed"] for r in runs),
                                 values=sum(complete(r, "value") for r in runs),
                                 anchors=sum(complete(r, "anchors") for r in runs),
                                 calls=sum(len(r["calls"]) for r in runs),
                                 mean_tokens=sum(tokens)/len(runs) if tokens and all(t is not None for t in tokens) else None)
        comparisons = {}
        for other in ROUTES[:2]:
            comparisons[other] = {
                "gained": sum(p[ROUTES[2]]["passed"] and not p[other]["passed"] for p in paired),
                "lost": sum(p[other]["passed"] and not p[ROUTES[2]]["passed"] for p in paired)}
        summary[family] = {"routes": routes, "delegate_relative_to": comparisons}
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    print(json.dumps(summarize(json.loads(parser.parse_args().receipt.read_bytes())["attempts"]), indent=2))
