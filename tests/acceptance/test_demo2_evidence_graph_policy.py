import pytest

from scripts.experiments.demo2_evidence_graph_policy import Choice, allocate, conservative_gain
from scripts.experiments.demo2_message_credit import credit, verdict
from scripts.experiments.demo2_message_controls import rewrap


def test_allocation_is_joint_and_permissions_are_not_points():
    def c(s,g,ok=True): return Choice("reader",s,g,ok)
    plan=allocate([[c(7,.8),c(1,1,False)],[c(4,.65)],[c(4,.6)],[c(0,0)]],8)
    assert plan["graphs"]==["baseline","reader","reader","baseline"]


def test_repeated_runs_cannot_substitute_for_meeting_count():
    def row(i,group): return dict(motif="split",meeting=group,pair=i,delivered={"reader":True,"cards":False,"self":False})
    def lcb(rows): return conservative_gain(rows,"reader",["cards","self"],motif="split",simultaneous_tests=2)
    assert lcb([row(i,"one") for i in range(100)])<0<lcb([row(i,i) for i in range(100)])
    assert lcb([]) is None
    with pytest.raises(ValueError): lcb([row(1,"one"),row(1,"one")])
    records=[row(i,i) for i in range(100)]
    for r in records: r["delivered"]["cards"]=True
    assert lcb(records)<0


def test_complementarity_and_format_sensitivity():
    result=credit({"empty":0,"A":0,"B":0,"AB":1,"AB_shared":0,"self":0})
    assert result["A"]==result["B"]==.5 and result["interaction"]==1
    case=dict(fields={"f":["yes"]},gold=[["yes",["S1|S2"],[]]],sources={"S1":"","S2":""})
    obj={"f":{"value":"yes","refs":["S2"]}}
    assert not verdict(obj,case)["passed"] and verdict(rewrap(obj,case),case)["passed"]
    assert not verdict(rewrap({"f":"yes"},case),case)["passed"]
