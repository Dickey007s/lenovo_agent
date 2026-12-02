from itertools import product
import json
from pathlib import Path

import pytest

from scripts.experiments.demo2_batch_budget import analyze, frontier_table, options


EVIDENCE = Path(__file__).resolve().parents[2] / "docs/evidence"


def test_every_breakpoint_matches_full_route_enumeration():
    archived = json.loads((EVIDENCE/"DEMO2-ALL-ROUTE-OPTIONS-20261122.json").read_bytes())
    final = json.loads((EVIDENCE/"DEMO2-BATCH-BUDGET-CHECKED-20261122.json").read_bytes())
    cohorts = {g: archived[g]["entries"] for g in ("equal_including_direct", "holdout")}
    cohorts["holdout_with_self_check"] = final["supplement"]["entries"]
    for g, entries in cohorts.items():
        by_id = {f"{e['case']}-{e['variant']}": e for e in entries}
        assert len(final["batches"][g]) == 8
        for result in final["batches"][g]:
            batch = [by_id[t] for t in result["tasks"]]
            assert len({e["case"] for e in batch}) == 3
            arms = list(batch[0]["routes"])
            baselines = [a for a in arms if a != "isolated"]
            assert frontier_table(batch, baselines)["intervals"] == result["intervals"]
            routes = list(product(arms, repeat=3))
            costs = {r: sum(t["routes"][a]["tokens"] for t, a in zip(batch, r)) for r in routes}
            scores = {r: sum(t["routes"][a]["passed"] for t, a in zip(batch, r)) for r in routes}
            for cap in {0, *(c+d for c in costs.values() for d in (-1, 0, 1))}:
                intervals = [i for i in result["intervals"] if i["from_inclusive"] <= cap
                             and (i["to_exclusive"] is None or cap < i["to_exclusive"])]
                assert len(intervals) == 1
                for key, value in intervals[0]["delivered"].items():
                    assert value == max((scores[r] for r in routes if costs[r] <= cap
                        and (not key.startswith("uniform") or len(set(r)) == 1)
                        and (not key.endswith("nonisolated") or "isolated" not in r)), default=None)


def test_failed_task_costs_budget_and_no_attempt_is_not_zero_correct():
    batch = [{"case": "failed", "variant": 1, "routes": {"direct": {"tokens": 100, "passed": False},
                         "isolated": {"tokens": 110, "passed": False}}}]
    rows = frontier_table(batch, ["direct"])["intervals"]
    assert rows[0]["delivered"]["adaptive_all"] is None
    assert rows[1]["from_inclusive"] == 100 and rows[1]["delivered"]["adaptive_all"] == 0


def test_invalid_usage_and_duplicate_tasks_rejected():
    with pytest.raises(ValueError):
        options([{"routes": {"direct": {"tokens": None, "passed": False}}}], ["direct"])
    with pytest.raises(ValueError):
        item = {"case": "a", "variant": 1, "routes": {"direct": {}, "isolated": {}}}
        analyze({"holdout": {"baselines": ["direct"], "entries": [item, item]}}, ["holdout"])
