import copy
import json
from graphlib import CycleError

import pytest

from scripts.experiments import demo2_public_agenda_transfer as study


@pytest.fixture
def cases():
    return study.replay.read(study.CASES)["cases"]


def test_two_prediction_views_differ_only_in_public_graph(cases):
    for i,case in enumerate(cases,1):
        plain,extra=[json.loads(study.messages(i,case,v)[1]["content"]) for v in study.VIEWS]
        assert plain == {k:extra[k] for k in ("case_id","task")}
        assert extra.keys()-plain.keys() == {"source_groups","work_units"}
        assert list(extra["source_groups"].values()) == [list(g) for g in case["groups"].values()]
        assert all(set(u)=={"id","work","needs","groups"} for u in extra["work_units"])
        for g in case["groups"].values():
            for paragraph in g.values():
                assert paragraph not in str(extra)
    assert [sum(not u["needs"] for u in c["units"]) for c in cases] == [2,1]


def test_unbound_and_cyclic_graph_never_reaches_router(cases):
    case=copy.deepcopy(cases[0])
    case["units"][0]["needs"]=["B"]
    case["units"][1]["needs"]=["A"]
    with pytest.raises(CycleError):
        study.structure(case)
    case=copy.deepcopy(cases[0])
    case["units"][0]["groups"]=["missing"]
    with pytest.raises(ValueError):
        study.structure(case)


def test_proposal_is_not_a_decision_and_absence_requires_scope(cases):
    c=cases[1]
    out={"items":{"增列编辑":{"value":"本段决议未列","refs":["S1","S3"]},
                  "发布候选推荐快照":{"value":"本段决议已列","refs":["S3"]}}}
    assert study.assess(c,out)["deliverable"]
    assert not study.assess(c,dict(out,extra="comment"))["deliverable"]
    out["items"]["增列编辑"]["refs"]=["S1"]
    result=study.assess(c,out)
    assert not result["deliverable"] and result["cells"][0]["value_ok"]
    out["items"]["增列编辑"]={"value":"本段决议已列","refs":["S1","S3"]}
    assert not study.assess(c,out)["cells"][0]["value_ok"]


def test_missing_output_is_kept_as_failure(cases):
    result=study.assess(cases[0],None)
    assert not result["schema"] and not result["deliverable"]
