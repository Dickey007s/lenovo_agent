from decimal import Decimal

import pytest

from scripts.experiments.demo2_mixed_transfer import execute, route, score
from scripts.experiments.demo2_disputed_evidence import signals
from scripts.experiments.audit_demo2_mixed_units import reference


ROWS={"table_0":["item","latest","prior"],"table_1":["income","$ 1,200","(400)"],"table_2":["yield","25%","-2"]}


def test_accounting_and_proof_scope():
    assert execute(["sub","R1C1","R1C2"],ROWS)==(Decimal(1600),{"table_1"})
    assert execute(["mul","R1C1","R2C1"],ROWS)==(Decimal(300),{"table_1","table_2"})
    assert route("numeric","net?",ROWS,dict(answer=1600,refs=["table_1"],calc=["sub","R1C1","R1C2"]))[0]=="direct"
    assert route("numeric","net?",ROWS,dict(answer=1600,refs=["table_2"],calc=["sub","R1C1","R1C2"]))[0]=="main"


@pytest.mark.parametrize("calc",["R0C1","12345",["eval","one","one"],["div","one",["sub","one","one"]]])
def test_unverifiable_math_does_not_authorize_early_stop(calc):
    assert route("numeric","net?",ROWS,dict(answer=1,refs=["table_1"],calc=calc))[0]=="main"


def test_stop_challenge_and_malformed_are_separate():
    src={"X":"a different subject","Y":"quartz measurements"}
    def route_for(val,refs):
        return route("polar","quartz?",src,dict(answer=val,refs=refs,calc=None))[0]
    assert route_for("yes",["Y"])=="direct"
    assert route_for("no",["X"])=="delegate"
    assert route_for("unknown",[])=="delegate"
    assert route_for("no",["Z"])=="main"


def test_asymmetric_errors_and_allowed_annotations():
    c=dict(kind="polar",src={"A":"a","B":"b"},gold="yes",alts=[["A"],["B"]])
    def s(val,refs):
        return score(c,dict(answer=val,refs=refs,calc=None))
    assert s("yes",["B"])["delivery"]
    assert s("yes",["A","B"])["value"] and not s("yes",["A","B"])["delivery"]
    assert s("unknown",[])["needless_return"]
    c.update(gold="unknown",alts=[[]])
    assert s("yes",["A"])["false_answer"] and not s("unknown",[])["false_answer"]


def test_mismatch_signal_is_not_a_value_disagreement_or_malformed_output():
    def cell(a,refs):
        return dict(answer=a,refs=refs,calc=None)
    src={"A":"first","B":"second"}
    draft=cell("no",["A","B"])
    assert not signals(draft,cell("no",["B","A"]),src)["disputed"]
    assert signals(draft,cell("no",["B"]),src)["disputed"]
    assert signals(draft,cell("yes",["B"]),src)["value_disagreement"]
    assert not signals(draft,cell("yes",["B"]),src)["disputed"]
    assert signals(draft,cell("no",["Z"]),src)["invalid"]
    assert not signals(cell("unknown",[]),cell("unknown",["A"]),src)["disputed"]


def test_scale_audit_is_based_on_unit_not_proximity_to_a_model_answer():
    assert reference("what percentage change?", "divide(2, 4), multiply(#0, const_100)",50)==0.5
    assert reference("what percent change?", "divide(2, 4)",.5)==.5
    assert reference("what was the amount?", "multiply(#0, const_100)",50)==50
