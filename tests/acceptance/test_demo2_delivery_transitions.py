import pytest

from scripts.experiments.demo2_delivery_transitions import transitions


def observed(arm, score):
    return {"case": "loan", "variant": 1, "arm": arm, "score": {"deliverable": score}}


@pytest.mark.parametrize(("base", "candidate", "label"), [
    (False, False, "both_fail"), (False, True, "rescued"),
    (True, False, "spoiled"), (True, True, "both_pass"),
])
def test_paired_transition(base, candidate, label):
    rows = [observed("serial", base), observed("isolated", candidate)]
    assert list(transitions(rows, ("serial",))) == [("loan", 1, "serial", label)]


@pytest.mark.parametrize("rows", [
    [], [observed("serial", False)],
    [observed("isolated", True), observed("isolated", False), observed("serial", True)],
    [observed("isolated", "false"), observed("serial", False)],
])
def test_incomplete_or_ambiguous_records_are_not_counted(rows):
    with pytest.raises(ValueError):
        list(transitions(rows, ("serial",)))
