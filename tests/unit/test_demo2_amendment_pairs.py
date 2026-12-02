import json
from pathlib import Path

from scripts.experiments.demo2_amendment_pairs import ENTRY, merge, packet, review_messages, score
from scripts.experiments.demo2_amendment_readout import bounded_entry, readout
from scripts.experiments.demo2_amendment_transfer import SPEC, dispatch, stand_alone
from scripts.experiments.demo2_amendment_transfer_readout import readout as transfer_readout


EVIDENCE = Path(__file__).resolve().parents[2] / "docs/evidence"
M = json.loads(SPEC.read_bytes())["meetings"][0]


def test_status_can_be_correct_with_incomplete_standalone_references():
    cell = {"content": {"value": M["correct_content"], "refs": ["M"]},
            "entry": {"value": ENTRY[0], "refs": ["V"]}}
    p = packet(M, "after")
    assert not score(M, "after", cell)["passed"]
    assert dispatch(p, cell) == ("local", "no_trigger")
    assert score(M, "after", stand_alone(p, cell))["passed"]
    assert cell["entry"]["refs"] == ["V"]
    assert score(M, "before", cell)["false_approval"]


def test_worker_may_not_change_neighbor_or_cite_undisclosed_sources():
    p = packet(M, "before")
    draft = {"content": {"value": M["correct_content"], "refs": ["M"]},
             "entry": {"value": ENTRY[1], "refs": ["M"]}}
    assert merge(draft, draft) is None
    assert bounded_entry(p, draft, draft) == (draft, "adopted")
    for reply, why in [({**draft, "content": {}}, "neighbor_changed"),
                       ({"entry": {"value": ENTRY[0], "refs":["V"]}}, "invalid_entry"),
                       ({"entry": {"value": ENTRY[1], "refs":[]}}, "invalid_entry")]:
        assert bounded_entry(p, draft, reply) == (draft, why)


def test_visible_extra_evidence_triggers_review_and_blind_input_hides_draft():
    p = packet(M, "before")
    draft = {"content": {"value": M["correct_content"], "refs": ["M"]},
             "entry": {"value": ENTRY[1], "refs": ["K", "M"]}}
    assert dispatch(p, draft)[0] == "blind"
    b = json.loads(review_messages(p, draft, "blind")[1]["content"])
    s = json.loads(review_messages(p, draft, "serial")[1]["content"])
    assert s.pop("prior_draft") == draft and b == s
    assert set(b["fields"]) == {"entry"} and b["records"] == p["records"]


def test_nonempty_but_wrong_evidence_is_not_a_truth_check():
    p = packet(M,"after")
    draft = {"content": {"value": M["correct_content"], "refs":["K"]},
             "entry": {"value": ENTRY[0], "refs":["V"]}}
    assert dispatch(p,draft)[0] == "local"
    assert not score(M,"after",stand_alone(p,draft))["passed"]


def test_archives_match_recorded_calls_scores_and_decisions():
    assert readout(EVIDENCE/"demo2-amendment-pairs-v1-20261122") == json.loads(
        (EVIDENCE/"DEMO2-AMENDMENT-ADOPTION-20261122.json").read_bytes())
    assert transfer_readout(EVIDENCE/"demo2-amendment-transfer-v1-20261122") == json.loads(
        (EVIDENCE/"DEMO2-AMENDMENT-TRANSFER-20261122.json").read_bytes())
