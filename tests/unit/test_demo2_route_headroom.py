import pytest

from scripts.experiments.demo2_route_headroom import analyze


def audit(costs):
    cases = {"pairs": [{"id": "example", "variants": [None]}]}
    rows = [dict(case="example", variant=1, arm=a, score={"deliverable": q}, calls=[{"tokens": c}])
            for a, q, c in costs]
    return analyze(rows, cases, ("single", "serial"))


@pytest.mark.parametrize(("costs", "window", "floor"), [
    ([(True, 8), (True, 7), (True, 4)], [4, 7], 4),
    ([(False, 1), (False, 0), (True, 9)], [9, None], 9),
    ([(False, 1), (True, 6), (False, 3)], None, 6),
    ([(True, 7), (True, 8), (True, 7)], None, 7),
    ([(False, 1), (False, 2), (False, 0)], None, None),
])
def test_budget_window_and_every_integer_cap(costs, window, floor):
    arms = ("single", "serial", "isolated")
    result = audit([(a,*x) for a,x in zip(arms,costs)])
    entry = result["entries"][0]
    assert entry["budget_window"] == window and entry["all_floor"] == floor
    for b in range(12):
        ranges = [s for s in result["common_per_todo_cap"] if s["from_inclusive"] <= b and
                  (s["to_exclusive"] is None or b < s["to_exclusive"])]
        assert len(ranges) == 1
        assert ranges[0]["without_isolation"] == any(q and c <= b for q,c in costs[:2])
        assert ranges[0]["with_isolation"] == any(q and c <= b for q,c in costs)


@pytest.mark.parametrize("rows", [
    [("serial", True, 4)], [("serial", True, 4), ("serial", False, 3)],
    [("single", True, 1), ("serial", True, 2), ("isolated", True, None)],
    [("single", "false", 1), ("serial", True, 2), ("isolated", True, 4)],
])
def test_no_silent_dropping_imputation_or_truthy_scores(rows):
    with pytest.raises(ValueError):
        audit(rows)


def test_cheap_first_draft_can_erase_a_three_call_only_window():
    rows = [dict(case="x", variant=1, arm=a, score={"deliverable": True}, calls=[{"tokens": c}])
            for a, c in (("single", 9), ("serial", 8), ("isolated", 5), ("direct", 2))]
    cases = {"pairs": [{"id": "x", "variants": [None]}]}
    assert analyze(rows[:3], cases, ("single", "serial"))["entries"][0]["budget_window"] == [5, 8]
    all_costs = analyze(rows, cases, ("single", "serial", "direct"))
    assert all(s["without_isolation"] == s["with_isolation"] for s in all_costs["common_per_todo_cap"])
