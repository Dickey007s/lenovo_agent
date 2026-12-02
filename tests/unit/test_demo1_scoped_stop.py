from dataclasses import replace
from itertools import permutations

from scripts.experiments.demo1_scoped_stop import Record, Scope, decide
from scripts.experiments.demo1_scoped_stop_replay import TARGET, cases, run


def locate(case):
    return decide(TARGET, case["records"], case["sources"], required_sources=case["required"])


def test_replay_has_frozen_expected_stops_and_role_only_failure():
    result = run()
    assert result["scope_exact"] == len(result["records"]) == 12
    assert "two_current_mislabeled" in result["location_gate_missed_conflict"]
    assert {"wrong_edition", "confirmed_supersession", "same_value"} <= set(result["location_gate_false_prompt"])


def test_scope_and_effective_change_are_not_filenames_or_recency():
    exercises = {c["id"]: c for c in cases()}
    scoped = locate(exercises["wrong_edition"])
    assert scoped.value == "周二" and scoped.excluded_scope == ("handoff",)
    chain = locate(exercises["supersession_chain"])
    assert chain.value == "周四" and chain.superseded == ("base", "change")
    assert [r.record for r in chain.changes] == ["change", "change2"]
    for permutation in permutations(exercises["supersession_chain"]["records"]):
        c = {**exercises["supersession_chain"], "records": permutation}
        assert locate(c) == chain


def test_location_gap_keeps_located_evidence_but_does_not_admit_choice():
    exercises = {c["id"]: c for c in cases()}
    gap = locate(exercises["repeated_quote"])
    assert gap.state == "source_location" and not gap.active
    assert [r.record for r in gap.located] == ["base"]
    assert gap.outstanding == ("handoff",)
    fixed = locate(exercises["paragraph_specific_quote"])
    assert fixed.state == "business_conflict" and {r.value for r in fixed.active} == {"周二", "周三"}


def test_no_replacement_from_unverified_draft_or_cycle_or_cross_scope():
    a = Record("a", TARGET, "周二", "a-doc", "周二正式排期", replaces=("b",))
    b = Record("b", TARGET, "周三", "b-doc", "已确认周三", replaces=("a",))
    texts = {a.source: a.quote, b.source: b.quote}
    for records in ((a, b), (replace(a, replaces=()), replace(b, approval="not_confirmed")),
                    (replace(a, replaces=(), scope=Scope("交接说明", "R8", "中文版", "交接日")), b)):
        verdict = decide(TARGET, records, texts, required_sources=())
        assert verdict.state == "unverified_change"
        assert verdict.superseded == ()


def test_raw_attachment_is_not_proof_that_all_required_facts_were_mapped():
    case = next(cases())
    first_only = {**case, "records": case["records"][:1]}
    missing = locate(first_only)
    assert missing.state == "missing_fact" and missing.outstanding == ("handoff",)
    assert [r.record for r in missing.located] == ["base"]
