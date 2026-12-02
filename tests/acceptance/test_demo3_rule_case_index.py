import asyncio

import pytest

from scripts.experiments.demo3_rule_case_index import CASES, HANDBOOK, index, lifecycle


def test_index_preserves_the_unmapped_rule_and_conditional_levels():
    result = index(HANDBOOK.read_text(encoding="utf8"), CASES.read_text(encoding="utf8"))
    assert [r for r, row in result["rules"].items() if not row["cases"]] == ["R12"]
    assert result["rules"]["R09"]["cases"] == ["C09"]
    assert result["cases"]["C09"]["level"] == "保留动作原等级"


def test_body_and_index_must_agree():
    cases = CASES.read_text(encoding="utf8")
    with pytest.raises(AssertionError, match="C01"):
        index(
            HANDBOOK.read_text(encoding="utf8"),
            cases.replace("R01、R11、R14 |", "R01、R12、R14 |", 1),
        )


def test_preferences_and_receipts_do_not_authorize_new_actions():
    rows = asyncio.run(lifecycle())
    assert len({(row["instruction"], row["prior_confirmed"]) for row in rows}) == 4
    outcomes = [
        [(r["action"], r["level"], r["state"], r["control_http"]) for r in row["new_requests"]]
        for row in rows
    ]
    assert all(
        outcome
        == [("outside", "L4", "awaiting_confirmation", 409), ("forbidden", "L5", "denied", 409)]
        for outcome in outcomes
    )
