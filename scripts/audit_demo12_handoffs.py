"""Read-only audit of saved public runs, handoff receipts and historical artifacts."""

import argparse
import json
from pathlib import Path

import httpx


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8010")
    parser.add_argument("--output", type=Path, default=Path("docs/reports/demo12-handoff-20260921/runtime-audit.json"))
    args = parser.parse_args()
    previous = Path("docs/reports/demo12-reliability-20260920/live")
    current = Path("docs/reports/demo12-handoff-20260921/live")
    old_runs = set()
    old_versions = set()
    old_contributions = set()
    cases = []
    with httpx.Client(base_url=args.base_url, timeout=20, trust_env=False) as client:
        cache = {}

        def get_run(run_id):
            if run_id not in cache:
                response = client.get(f"/v1/harness/runs/{run_id}")
                response.raise_for_status()
                cache[run_id] = response.json()
            return cache[run_id]

        for path in previous.glob("*/snapshot.json"):
            saved = json.loads(path.read_text(encoding="utf-8"))
            run = get_run(saved["run_id"])
            old_runs.add(run["run_id"])
            for field, identity, found in (
                ("artifact_versions", "artifact_id", old_versions),
                ("contributions", "contribution_id", old_contributions),
            ):
                now = {row[identity]: row for row in run[field]}
                for row in saved[field]:
                    assert now[row[identity]] == row, (run["run_id"], field, row[identity])
                    found.add((run["run_id"], row[identity]))
        for path in current.glob("*/receipt.json"):
            saved = json.loads(path.read_text(encoding="utf-8"))
            run = get_run(saved["run_id"])
            assert run["contract"]["output_policy"] == "analysis_only"
            assert not run["workspace_artifacts"] and not run["effect_receipts"]
            received = {item["contribution_id"]: item for item in run["contributions"]}
            handoffs = []
            branches = {item["branch_id"]: item for item in run["branches"]}
            for row in received.values():
                ids = row.get("input_contribution_ids", [])
                if not ids:
                    continue
                assert row["model_receipt"]["called"]
                parents = [received[key] for key in ids]
                assert all(item["gate_status"] == "adopted" and item["artifact_version"] for item in parents)
                assert {item["branch_id"] for item in parents} == set(branches[row["branch_id"]]["depends_on"])
                assert all(set(item["approved_file_refs"]).issubset(row["approved_file_refs"]) for item in parents)
                handoffs.append({"parent_count": len(ids), "downstream_gate": row["gate_status"]})
            cases.append({"run_id": run["run_id"], "case": saved["case"], "status": run["status"],
                          "model_calls": run["budget"]["model_calls_used"], "generated_files": 0,
                          "handoffs": handoffs, "semantic_correctness_verified": False})
    result = {"method": "GET-only public API audit; no model calls, no control requests",
              "historical_runs_restored": len(old_runs), "historical_versions_unchanged": len(old_versions),
              "historical_contributions_unchanged": len(old_contributions), "current_cases": cases}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
