"""Post-hoc control: recalculate policy status from the unchanged first-draft finding."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from . import demo2_pivotal_review_factorial as study


def project_status(answer, states):
    if not isinstance(answer, dict) or set(answer) != {"status", "finding", "refs"}:
        return answer
    finding = answer["finding"]
    if not isinstance(finding, str) or finding not in states:
        return answer
    return {**answer, "status": states[finding]}


def review(output):
    manifest = json.loads((output / "freeze.json").read_bytes())
    if sha256(Path(study.__file__).read_bytes()).hexdigest() != manifest["code_sha"]:
        raise ValueError("family mappings must match the code frozen before calls")
    auth = study.audit(output)
    rows = {}
    totals = {"status": 0, "finding": 0, "structure": 0, "references": 0, "strict": 0, "false_ready": 0}
    for case in manifest["cases"]:
        ident = case["id"]
        first = json.loads((output / ident / "draft.json").read_bytes())
        prior = first["parsed"]
        proposed = project_status(prior, study.FAMILIES[case["family"]]["states"])
        g = study.grade(proposed, case["expected"], case["packet"], available=not first["receipt"].get("error"))
        rows[ident] = dict(
            prior=prior.get("status") if isinstance(prior, dict) else None,
            projected=proposed.get("status") if isinstance(proposed, dict) else None,
            outcome=g,
        )
        for key in totals:
            totals[key] += g[key]
    return dict(
        method="Post-hoc; fixed pre-call family value-to-status map. No new refs or findings. No model calls.",
        cases=len(rows), totals=totals, changed=[k for k, v in rows.items() if v["prior"] != v["projected"]],
        full_blind_strict=auth["totals"]["whole_blind"]["strict"], rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    study.save(args.destination, review(args.evidence))
