import pytest

from scripts.experiments.demo2_field_tradeoffs import compare


def test_better_value_and_worse_evidence_are_not_a_tie():
    a, b = ("task", 1, "date", "value"), ("task", 1, "date", "refs")
    report = compare({a: True, b: False}, {a: False, b: True})
    assert report["counts"] == dict(gain=1, loss=1, both_pass=0, both_fail=0)
    assert {(x["criterion"], x["isolated"]) for x in report["changes"]} == {("value", "gain"), ("refs", "loss")}


@pytest.mark.parametrize("left,right", [({}, {}), ({"a": True}, {}), ({"a": 1}, {"a": False})])
def test_comparison_rejects_empty_unpaired_or_non_boolean_data(left, right):
    with pytest.raises(ValueError):
        compare(left, right)
