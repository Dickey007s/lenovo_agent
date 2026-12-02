import pytest

pytest.importorskip("openpyxl",reason="uses the archived office-evidence fixture")
pytest.importorskip("pypdf",reason="uses the archived office-evidence fixture")
from scripts.experiments.demo2_next_evidence import Experiment, ROLE, ROW, model


def test_equal_cost_frontiers_and_full_row_control():
    e=model()
    assert [e.frontier(b)["固定查项"]["guaranteed"] for b in range(5)]==[0,0,1,1,2]
    assert [e.optimal(e.start,b)[0] for b in range(5)]==[0,0,1,2,2]
    assert e.frontier(3)["ec2"]["guaranteed"]==2
    assert e.choose("lookahead",e.start,3)==ROLE
    bulk=model(True)
    assert bulk.advice(3,verified_domain=True)["next"]==ROW


def test_conditional_choice_refuses_unbounded_or_empty_models():
    e=model()
    assert e.advice(3,verified_domain=False)=={"status":"域未核实","certified":{},"next":None}
    assert e.advice(3,verified_domain=True,ids=[])["status"]=="证据不一致"
    ops=e.split(e.start,ROLE)["运营"]
    assert e.advice(0,verified_domain=True,ids=ops)["status"]=="已确定"
    with pytest.raises(ValueError):
        e.advice(-1,verified_domain=True)


def test_complementary_sources_need_lookahead_not_another_reader():
    ws=[dict(observations={"a":a,"b":b,"r":0},out={"decision":a^b}) for a in (0,1) for b in (0,1)]
    e=Experiment(ws,("r","a","b"),("decision",))
    assert e.choose("immediate",e.start,2) is None and e.edges(e.start)==4
    assert e.optimal(e.start,2)==(1,"a")
    for i in e.start:
        path,out=e.follow("lookahead",2,i)
        assert [a for a,_ in path]==["a","b"] and out==ws[i]["out"]
