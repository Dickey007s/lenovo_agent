"""Read-only public Snapshot comparison across an explicitly performed API restart."""

import argparse
import json
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["capture", "compare"])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-id", action="append", default=[])
    args = parser.parse_args()
    before = json.loads(args.output.read_text(encoding="utf-8")) if args.mode == "compare" else {}
    ids = list(before) if before else args.run_id
    assert ids, "Explicit Run IDs are required"
    captured = {}
    with httpx.Client(base_url="http://localhost:8010/v1/harness", trust_env=False) as client:
        for run_id in ids:
            response = client.get(f"/runs/{run_id}")
            response.raise_for_status()
            run = response.json()
            captured[run_id] = {key: run[key] for key in (
                "run_id", "task_id", "run_sequence", "parent_run_id", "status", "branches",
                "artifact_versions", "commits", "workspace_artifacts", "contributions", "worker_runs",
            )}
            captured[run_id]["model_calls_used"] = run["budget"]["model_calls_used"]
            captured[run_id]["elapsed_ms"] = run["budget"]["elapsed_ms"]
    if before:
        assert captured == before, "Checkpoint facts differ; do not claim restart preservation"
        output = args.output.with_name("checkpoint-comparison.json")
        output.write_text(json.dumps({"passed": True, "run_count": len(ids), "run_ids": ids,
                                      "preserved": list(next(iter(captured.values()))),
                                      "scope": "single-host PostgreSQL; settled runs only; no provider replay"},
                                     ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"PASS: {len(ids)} settled Run snapshots preserved, no additional calls")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(captured, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Captured {len(ids)} settled Run snapshots")


if __name__ == "__main__":
    main()
