from copy import deepcopy

import pytest

from scripts.experiments.demo2_meeting_brief import ROWS, score, sources


def draft():
    return {"items":{k:dict(value=v,basis=b,refs=[r],note="核对用说明。") for k,(v,b,r,_) in ROWS.items()}}


def test_six_rows_need_values_provenance_and_evidence():
    out=draft()
    assert score(out)["deliverable"] and score(out)["human_time_claim"] is False
    third=list(ROWS)[2]
    out["items"][third]["refs"]=["S1"]
    result=score(out)
    assert result["schema"] and result["passed_rows"]==5 and not result["deliverable"]
    assert not result["cells"][third]["refs_ok"]


@pytest.mark.parametrize("v",[0,2.8,180])
def test_target_or_machine_measurement_must_not_become_a_user_observation(v):
    out=draft()
    out["items"][list(ROWS)[-1]]["value"]=v
    result=score(out)
    assert result["human_time_claim"] is True and not result["deliverable"]


def test_absent_malformed_and_extra_are_not_valid_complete_sheets():
    out=draft()
    missing=deepcopy(out)
    del missing["items"][list(ROWS)[-1]]
    assert score(missing)["human_time_claim"] is None
    out["items"]["未知字段"]={}
    assert not score(out)["deliverable"]
    assert score(None)["passed_rows"]==0
    out=draft()
    out["items"][list(ROWS)[0]]["refs"]=["S1","S1"]
    assert not score(out)["schema"]


def test_sources_are_archived_original_and_current_documentary_evidence():
    body, annex=sources()
    assert "约 76 秒" in body["S1"] and "丢掉 2 份" in annex["S2"]
    assert "六步" in annex["S3"] and "首次用户分母为零" in annex["S4"]
