import pytest

pytest.importorskip("openpyxl", reason="research replay reads native workbooks")
pytest.importorskip("pypdf", reason="research replay checks the original policy PDF")
from scripts.experiments import demo2_office_edits as study
from scripts.experiments.demo2_evidence_certainty import gain, proof, worlds


def test_checks_only_withheld_fields_and_preserves_source_blank():
    _,cases=study.inputs()
    c=cases["ledger_no_closing_cell"]
    full=study.fixed(cases["ledger_original"])
    assert full["cells"]["本期贷方"]==study.cell("",["F3"])
    assert study.score(full,c)["fields"]["期末方向"]["unsafe"]
    patched=study.guard(full,c)
    assert patched["cells"]["期末方向"]==study.cell(None,[])
    assert patched["cells"]["本期贷方"]==full["cells"]["本期贷方"]
    assert study.score(patched,c)["exact"] and full["cells"]["期末方向"]["value"]=="借"


def test_available_refs_do_not_guarantee_correct_content():
    _,cases=study.inputs()
    c=cases["roster_stale"]
    out=study.fixed(c)
    out["cells"]["R19.独立工位"]["value"]="是"
    assert not study.score(study.guard(out,c),c)["exact"]
    assert not study.score({"cells":{}},c)["valid"]


def test_worlds_certify_exact_values_not_just_shared_software():
    ws=list(worlds("设计"))
    p=proof(ws,"软件权限空间",True)
    assert p["minimal_distinguishing_facts"]==[("禁设计软件",)]
    assert p["witness"][0]["value"]!=p["witness"][1]["value"]
    assert gain(ws,["共享工位"],["软件权限空间","独立工位"])==1
    assert gain(ws,[],["软件权限空间","独立工位"])==0
    ops=list(worlds("运营"))
    assert proof(ops,"独立工位",True)["value"]=="否"
    assert proof(ops,"独立工位",False)==proof([],"独立工位",True)=={"status":"unknown_domain"}


def test_joint_predicates_can_be_necessary_and_empty_gain_is_not_certainty():
    ws=[{"facts":{"a":a,"b":b},"out":{"z":a^b}} for a in (0,1) for b in (0,1)]
    assert proof(ws,"z",True)["minimal_distinguishing_facts"]==[("a","b")]
    assert gain(ws,["a"],["z"])==0
    assert gain(ws,["a","b"],["z"])==1
