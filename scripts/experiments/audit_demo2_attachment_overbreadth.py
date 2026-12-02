"""Classify rejected responses without relaxing or re-running the frozen merge."""

import argparse
import json
from pathlib import Path

from .demo2_attachment_slot_study import audit, source_proof
from .demo2_evidence_slot_merge import decode_reply
from .demo2_zh_intake_contracts import save


def diagnose(out):
    scored = audit(out)
    manifest = json.loads((out / "freeze.json").read_bytes())
    rejected = {}
    for row in manifest["cases"]:
        ident = row["id"]
        required = dict(source_proof(row["packet"], "compatibility") or ())
        for arm, check in scored["rows"][ident]["reviews"].items():
            if check["status"] != "incomplete_or_wrong_evidence":
                continue
            capture = json.loads((out / ident / (arm + ".json")).read_bytes())
            cells = decode_reply(capture["raw"])["cells"]
            approved = {k: v for r in row["packet"]["工作簿预览"]["C"] for k, v in r["cells"].items()}
            extra = sorted(cells.keys() - required.keys())
            rejected[f"{ident}/{arm}"] = dict(
                expected_missing=sorted(required.keys() - cells.keys()),
                value_mismatches=sorted(k for k in cells.keys() & required.keys() if cells[k] != required[k]),
                extra=extra, extra_values_match_raw=all(approved.get(k) == cells[k] for k in extra),
            )
    return rejected


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("in_dir", type=Path)
    p.add_argument("destination", type=Path)
    args = p.parse_args()
    save(args.destination, diagnose(args.in_dir))
