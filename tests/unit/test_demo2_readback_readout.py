from io import StringIO

import pytest

from scripts.experiments.demo2_readback_readout import HEADER, read_rows, summarize


def read(*data):
    return read_rows(StringIO("\n".join([",".join(HEADER), *data])))


def score(reviewer="p01", form="A", familiarity="first", end="finished", help_stop="no"):
    return ",".join([reviewer, form, familiarity, end, "no", help_stop, *["ok"] * 6, "no", "no"])


def test_empty_sheet_has_no_measured_result():
    report = summarize(read())
    assert report["state"] == "awaiting_participants"
    assert report["returned"] == report["first"]["n"] == 0


def test_assisted_card_is_not_independent_and_stopped_in_denominator():
    result = summarize(read(score(), score("p02", "B", end="stopped", help_stop="yes"),
                            score("p03", familiarity="familiar")))
    counts = result["first"]
    assert result["returned"] == 3
    assert (counts["n"], counts["unfinished"], result["familiar"], result["received_help"]) == (2, 1, 1, 1)
    assert (counts["unaided_done"], counts["unaided_stop"], counts["unaided_both"]) == (2, 1, 1)
    assert result["first_by_form"]["B"]["unaided_stop"] == 0


def test_missing_answers_are_not_correct_and_critical_flags_are_separate():
    row = ",".join(["p07", "B", "first", "stopped", "no", "no", "ok", "wrong", "", "unsure", "", "", "yes", "no"])
    result = summarize(read(row))["first"]
    assert result["first_answer_categories"]["done_basis"] == {"omitted": 1}
    assert result["critical_flags"]["receipt_as_delegate"] == 1
    assert result["unaided_done"] == result["unaided_stop"] == 0


def test_duplicate_or_conflicting_entries_are_rejected():
    with pytest.raises(ValueError, match="repeated"):
        read(score(), score())
    with pytest.raises(ValueError, match="critical error"):
        read(score().removesuffix("no,no") + "yes,no")
