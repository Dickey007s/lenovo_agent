import json

import pytest

from scripts.experiments import demo2_legacy_score_replay as study


@pytest.fixture
def facts():
    return {**dict.fromkeys(study.RATIOS, 0.5), **dict.fromkeys(study.FLAGS, False),
            "independent_root_count": 2, "benefit_candidates": [], "model_route": study.MODES[0]}


@pytest.mark.parametrize("key,value", [
    ("dependency_coupling", float("nan")), ("source_disjointness", True), ("work_granularity", 2),
    ("human_gate", "false"), ("independent_root_count", 2.0), ("benefit_candidates", {}),
    ("model_route", "unknown"), ("extra", 1),
])
def test_reject_invalid_model_facts(facts, key, value):
    with pytest.raises(ValueError):
        study.validate({**facts, key: value})


def test_router_observes_only_six_task_instructions():
    tasks = study.jobs()
    assert len(tasks) == len(set(tasks.values())) == 6
    for i, (key, task) in enumerate(tasks.items(), 1):
        messages = study.messages_for(i, task)
        assert messages[0]["content"] == study.old.SYSTEM
        assert json.loads(messages[1]["content"]) == {"case_id": f"T{i:02}", "task": task}


def test_offline_selection_never_replaces_a_draft_on_failure_or_block():
    arms = dict(full_history=True, serial=False, isolated=False)
    pairs = {(f,1):arms for f in ["fail", "blocked", "fixed", "chosen"]}
    p = {"fail":None, "blocked":dict(route=study.MODES[2],blocked=True),
         "fixed":dict(route=study.MODES[1],blocked=False), "chosen":dict(route=study.MODES[2],blocked=False)}
    r = study.compare(p, pairs)
    assert r["n"] == 4
    assert (r["selected_isolated"], r["passed"], r["possible_rescues_vs_primary"]) == (1,3,0)
    assert r["comparisons"] == {"full_history":{"saved":0,"lost":1}, "serial":{"saved":3,"lost":0}}


def test_genuine_rescue_not_canceled_by_a_different_loss():
    predictions={"one":dict(route=study.MODES[2],blocked=False)}
    r=study.compare(predictions,{("one",1):dict(full_history=False,serial=True,isolated=True),
                                  ("one",2):dict(full_history=True,serial=True,isolated=False)})
    assert r["comparisons"]["full_history"] == {"saved":1,"lost":1}
    assert r["possible_rescues_vs_primary"] == 1
