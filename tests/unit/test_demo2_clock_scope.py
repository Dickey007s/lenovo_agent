import json
from pathlib import Path

import pytest

from scripts.experiments.demo2_clock_binding import combine
from scripts.experiments.demo2_clock_handoff_audit import inspect, resolve_emphasis
from scripts.experiments.demo2_clock_readout import readout
from scripts.experiments.demo2_clock_review import clock_proof, grade, inputs, local_review
from scripts.experiments.demo2_clock_scope import Span, audit


E = Path(__file__).resolve().parents[2]/"docs/evidence"


def test_two_witnesses_really_satisfy_each_constraint_and_disagree_on_deadline():
    r = clock_proof()["even_if_same_start_and_trial"]
    assert r["verdict"] == "unresolved"
    for key in ("within","over"):
        t=r[key]["historical_example"]
        assert t["decision"]-t["submitted"]==2800
        assert t["finished"]>=t["decision"]
        assert (t["finished"]-t["submitted"]<=180000)==(key=="within")


@pytest.mark.parametrize("lag,expected",[(0,"supported"),(177200,"supported"),(177201,"refuted")])
def test_bounded_handoff_can_prove_or_refute_without_measuring_whole_directly(lag,expected):
    obs=[Span("a","request","decision",2800,2800),Span("a","decision","receipt",lag,lag)]
    assert audit(obs,"a","request","receipt",180000)["verdict"]==expected
    assert audit(obs,"another","request","receipt",180000)["verdict"]=="unresolved"


def test_conflicting_measurements_fail_closed():
    obs=[Span("a","x","y",10,11),Span("a","x","y",12,13)]
    assert audit(obs,"a","x","y",20)["verdict"]=="inconsistent"
    with pytest.raises(ValueError):
        Span("a","x","y",4,3)


def test_target_repair_does_not_discard_the_observed_value_or_other_rows():
    _,ds=inputs()
    for d in ds:
        assert grade(local_review(d["rows"]),d)["passed"]
    d=next(x for x in ds if "isolated" in x["origins"])
    assert not grade({"drop":dict(A=[],B=[],C=[d["rows"]["C"]["note"]],D=[])},d)["passed"]
    assert combine(None,{},d["rows"],{}) is None


def test_layout_diagnostic_never_fixes_a_changed_number_or_ambiguous_row():
    src="| L4 | **六步** | 2.8 秒 |"
    assert resolve_emphasis("| 六步 | 2.8 秒 |",src)=="| **六步** | 2.8 秒 |"
    assert resolve_emphasis("六步 | 8.2 秒",src) is None
    assert resolve_emphasis("| 六步 |",src+"\n"+src) is None


def test_known_grammar_cannot_be_used_as_an_open_ended_approval_gate():
    _,ds=inputs()
    d=next(x for x in ds if "isolated" in x["origins"])
    rows={**d["rows"],"C":{**d["rows"]["C"],"note":"约 2.8 秒出判定，所以整项办理一定没超时。"}}
    assert local_review(rows)["drop"]["C"]==[]  # a missed claim, not evidence for approval


def test_published_results_are_reproducible_from_provider_and_equipment_receipts():
    first=E/"demo2-clock-review-v1-20261122"
    second=E/"demo2-clock-binding-v1-20261122"
    assert readout(first,second)==json.loads((E/"DEMO2-CLOCK-SCOPE-20261122.json").read_bytes())
    assert inspect(second)==json.loads((E/"DEMO2-CLOCK-HANDOFF-20261122.json").read_bytes())
