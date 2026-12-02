import asyncio
import json
from copy import deepcopy

import pytest

from scripts.experiments.replay_demo2_manifest_v2 import (
    GOLD,
    MANIFEST,
    ROUTES,
    execute,
    fixture_unit,
    replay,
    score,
)


@pytest.fixture
def dependent():
    manifest = json.loads(MANIFEST.read_bytes())
    case = next(case for case in manifest["cases"] if case["id"] == "dependent_a")
    gold = json.loads(GOLD.read_bytes())["cases"][case["id"]]
    return case, manifest["sources"], gold


def test_all_cases_match_held_separate_labels():
    result = asyncio.run(replay())
    assert result["passed"] == result["attempts"] == 12
    assert result["provider_calls"] == 0 and result["net_benefit"] is None


@pytest.mark.parametrize("route", ROUTES)
def test_same_ledger_with_changed_threshold_changes_downstream_value(dependent, route):
    case, sources, _ = dependent
    original = asyncio.run(execute(case, sources, route))
    modified = deepcopy(sources)
    modified[case["rule"]]["rows"]["2"][0] = 101
    result = asyncio.run(execute(case, modified, route))
    assert original["claims"][1]["value"] == 240
    assert result["claims"][1]["value"] == 140
    upstream, downstream = result["stage_receipts"]
    assert upstream["output_digest"] == downstream["handoff_digest"]
    assert list(downstream["direct_source_refs"]) == [case["ledger"]]


def test_direct_dependent_call_cannot_fall_back_to_guessing_rule(dependent):
    case, sources, _ = dependent
    ref = case["ledger"]
    with pytest.raises(ValueError, match="missing rule handoff"):
        asyncio.run(fixture_unit("read_ledger", ref, sources[ref], None, True))


@pytest.mark.parametrize(
    "mutation,failed_check",
    [
        ("wrong_total", "value_correct"),
        ("wrong_column", "anchors_complete"),
        ("missing_rule_anchor", "anchors_complete"),
        ("wrong_handoff", "trace_valid"),
        ("duplicate_claim", "value_correct"),
    ],
)
def test_bad_outputs_do_not_pass(dependent, mutation, failed_check):
    case, sources, gold = dependent
    result = asyncio.run(execute(case, sources, "bounded_delegate"))
    ledger = result["claims"][1]
    if mutation == "wrong_total":
        ledger["value"] = 9999
    elif mutation == "wrong_column":
        ledger["anchors"][1]["column"] = 2
    elif mutation == "missing_rule_anchor":
        ledger["anchors"].pop(0)
    elif mutation == "wrong_handoff":
        result["stage_receipts"][1]["handoff_digest"] = "stale"
    else:
        result["claims"].append(ledger)
    checks = score(case, sources, gold, result)
    assert not checks["pass"]
    assert not (checks["trace_valid"] if failed_check == "trace_valid"
                else checks["claims"]["qualified_amount"][failed_check])


def test_bounded_route_exposes_independent_roots_without_handoff():
    result = asyncio.run(replay())
    case = next(case for case in result["rows"] if case["case_id"] == "independent_a")
    p0, p1, p2 = case["routes"]
    assert p0["claims"] == p1["claims"] == p2["claims"]
    assert [receipt["wave"] for receipt in p1["stage_receipts"]] == [1, 2]
    assert [receipt["wave"] for receipt in p2["stage_receipts"]] == [1, 1]
    assert all(receipt["handoff_digest"] is None for receipt in p2["stage_receipts"])
