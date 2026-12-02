"""Separate the value of adding an arm from the value of knowing the answer."""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path


ARMS = ("full_history", "serial", "isolated")


def analyze(rows):
    cells = defaultdict(dict)
    for row in rows:
        key, variant = row["case"], row["variant"]
        verdict = {arm: row["routes"][arm]["passed"] for arm in ARMS}
        if variant in cells[key] or not all(type(v) is bool for v in verdict.values()):
            raise ValueError("duplicate variant or non-boolean verdict")
        cells[key][variant] = verdict
    if not cells or any(set(pair) != {1, 2} for pair in cells.values()):
        raise ValueError("need exactly two matched versions per family")
    records = [r for pair in cells.values() for r in pair.values()]

    def score(arms):
        # The first three quantities use all labels; none is a deployment score.
        count = lambda samples, a: sum(r[a] for r in samples)
        family_max = {k: max(count(pair.values(), a) for a in arms)
                      for k, pair in cells.items()}
        return dict(fixed=max(count(records, a) for a in arms),
                    family=sum(family_max.values()), per_family=family_max,
                    individual=sum(any(r[a] for a in arms) for r in records))

    def sibling(order):
        hits = referrals = 0
        for pair in cells.values():
            for v in (1, 2):
                train = pair[3-v]
                # Ties, including all failures, follow the supplied global order.
                a = max(order, key=train.__getitem__)
                hits += pair[v][a]
                referrals += a == "isolated"
        return dict(passed=hits, isolated=referrals)

    sensitivity = []
    for order in permutations(ARMS):
        simple = tuple(a for a in order if a != "isolated")
        sensitivity.append(dict(order=order, without=sibling(simple), with_arm=sibling(order)))
    return dict(tasks=len(records), without=score(ARMS[:2]), with_arm=score(ARMS),
                sibling_readout=sensitivity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path, help="repository evidence folder")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = {}
    for cohort, name, key in (
        ("first", "DEMO2-ALL-ROUTE-OPTIONS-20261122.json", "equal_including_direct"),
        ("second", "DEMO2-BATCH-BUDGET-CHECKED-20261122.json", "supplement"),
    ):
        raw = (args.sources / name).read_bytes()
        out[cohort] = dict(source=name, sha256=sha256(raw).hexdigest(),
                           **analyze(json.loads(raw)[key]["entries"]))
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
