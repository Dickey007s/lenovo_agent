import pytest

from scripts.experiments.demo2_meeting_replay import (
    Claim,
    Event,
    collect_windows,
    locate,
    replay,
    revision_context,
)

ORIGIN = "Alex will send the test report on Friday."
CHANGE = "Correction: send the test report only after sign-off."
ORIGINAL = Event("report", "commit", 0, ORIGIN, patch=(
    Claim("deliverable", "test report", "test report"),
    Claim("owner", "Alex", "Alex"),
    Claim("deadline", "Friday", "Friday"),
))


def test_context_windows_cover_every_turn_with_stable_overlap():
    windows = []

    def scan(window):
        windows.append(tuple(i for i, _ in window))
        return ()

    collect_windows(("abcd",) * 5, scan, max_chars=12, overlap=1)
    assert windows == [(0, 1, 2), (2, 3, 4)]


def test_window_reader_cannot_supply_a_quote_from_an_unseen_turn():
    with pytest.raises(ValueError, match="reader_event_outside_window"):
        collect_windows(("Intro", "Later"), lambda _: (Event("x", "proposal", 1, "Later"),), max_chars=5)


def test_grounded_amendment_merges_fields_without_creating_a_second_item():
    turns = (ORIGIN, "Other agenda item.", CHANGE)
    amend = Event("report", "amend", 2, CHANGE, locate(ORIGIN, 0, ORIGIN), (
        Claim("condition", "after sign-off", "after sign-off"),
    ))
    result = replay(turns, (amend, ORIGINAL, ORIGINAL))
    assert not result.rejected
    assert set(result.items) == {"report"}
    item = result.items["report"]
    assert item.status == "conditional"
    assert item.facts["owner"].value == "Alex"
    assert item.facts["condition"].evidence.turn == 2
    assert [ref.turn for ref in item.history] == [0, 2]


def test_stale_revision_does_not_replace_the_current_head():
    discontinue = "The report is cancelled."
    turns = (ORIGIN, CHANGE, discontinue)
    head = locate(ORIGIN, 0, ORIGIN)
    amend = Event("report", "amend", 1, CHANGE, head, (Claim("condition", "sign-off", "sign-off"),))
    stale = Event("report", "withdraw", 2, discontinue, head)
    result = replay(turns, (ORIGINAL, amend, stale))
    assert result.items["report"].status == "needs_review"
    assert result.items["report"].head.turn == 1
    assert result.rejected == ((stale, "stale_or_overlapping_transition"),)


def test_explicit_clear_removes_only_the_superseded_deadline():
    change = "Friday no longer applies; wait for sign-off."
    amend = Event("report", "amend", 1, change, locate(ORIGIN, 0, ORIGIN), (
        Claim("deadline", None, "Friday no longer applies"),
        Claim("condition", "wait for sign-off", "wait for sign-off"),
    ))
    item = replay((ORIGIN, change), (ORIGINAL, amend)).items["report"]
    assert item.status == "conditional"
    assert "deadline" not in item.facts
    assert item.facts["owner"].value == "Alex"


def test_duplicate_text_within_a_turn_does_not_get_an_arbitrary_anchor():
    result = replay((ORIGIN + ORIGIN,), (ORIGINAL,))
    assert not result.items
    assert result.rejected == ((ORIGINAL, "quote_ambiguous"),)


def test_an_anchor_cannot_be_used_to_invent_a_deadline():
    guessed = Event("report", "amend", 1, CHANGE, locate(ORIGIN, 0, ORIGIN), (
        Claim("deadline", "Monday", "after sign-off"),
    ))
    result = replay((ORIGIN, CHANGE), (ORIGINAL, guessed))
    assert result.items["report"].facts["deadline"].value == "Friday"
    assert result.rejected == ((guessed, "field_value_not_in_quote"),)


def test_withdrawal_is_visible_but_cannot_be_reopened_by_a_bare_amendment():
    cancel = "Do not send the test report."
    withdraw = Event("report", "withdraw", 1, cancel, locate(ORIGIN, 0, ORIGIN))
    amend = Event("report", "amend", 2, CHANGE, locate(cancel, 1, cancel), (
        Claim("condition", "sign-off", "sign-off"),
    ))
    result = replay((ORIGIN, cancel, CHANGE), (amend, withdraw, ORIGINAL))
    assert result.items["report"].status == "withdrawn"
    assert result.rejected == ((amend, "transition_not_allowed"),)


def test_search_across_windows_keeps_the_original_and_a_late_chinese_change():
    origin = "周五提交兼容报告。"
    turns = (origin, *("当前讨论另一议题。",) * 9, "更正：等审批通过再提交兼容报告。")
    commit = Event("compat", "commit", 0, origin, patch=(Claim("deliverable", "兼容报告", "兼容报告"),))
    item = replay(turns, (commit,)).items["compat"]
    refs = dict(revision_context(turns, item))
    assert refs[0] == origin
    assert refs[10] == turns[10]
    assert len(refs) < len(turns)
