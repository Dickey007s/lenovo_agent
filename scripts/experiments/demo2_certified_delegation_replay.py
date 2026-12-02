"""Leave one target out of a known-workbook stress replay; not an external test set."""

import argparse
import json
from pathlib import Path

from scripts.experiments.demo2_certified_delegation import Action, EvidenceWorld, Sample, compare

ACTIONS = (
    Action("fixed_reader", frozenset({"verified_row"}), 1),
    Action("same_agent", frozenset({"verified_row"}), 2),
    Action("isolated_agent", frozenset({"verified_row"}), 2, delegated=True),
)
WORLDS = (
    EvidenceWorld("retain_partial", (("verified_row", "unavailable"),)),
    EvidenceWorld("deliver", (("verified_row", "available"),)),
)


def evaluate(raw):
    recoverable = {
        key: (
            row["program"]["compatibility_verified"],
            row["reviews"]["self"]["stress_summary"]["compatibility_verified"],
            row["reviews"]["blind"]["stress_summary"]["compatibility_verified"],
        )
        for key, row in raw["rows"].items()
        if row["draft"]["compatibility_verified"]
    }
    if len(recoverable) < 2:
        raise ValueError("need at least two targets with a validated starting draft")
    rows = {}
    for held_key, outcomes in recoverable.items():
        # Every held case starts from the same synthetic loss of one certified slot.
        # No route outcome of the held case influences its selection.
        training = tuple(
            Sample(1, tuple((("verified_row", "available"),) if passed else () for passed in other))
            for key, other in recoverable.items() if key != held_key
        )
        comparison = compare(WORLDS, ACTIONS, training, observed={}, budget=2, authorized=True)
        policy = comparison.candidate
        arms = {a.key: accepted for a, accepted in zip(ACTIONS, outcomes, strict=True)}
        rows[held_key] = {
            "selected": policy.action,
            "estimated_certification": str(policy.certification),
            "estimated_gain_over_nondelegation": str(comparison.estimated_gain),
            "adaptive": arms.get(policy.action, False),
            **arms,
        }
    return {
        "rows": rows,
        "successes": {key: sum(row[key] for row in rows.values())
                      for key in ("adaptive", *(a.key for a in ACTIONS))},
        "excluded": sorted(raw["rows"].keys() - recoverable.keys()),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.results.read_text(encoding="utf-8"))), indent=2))
