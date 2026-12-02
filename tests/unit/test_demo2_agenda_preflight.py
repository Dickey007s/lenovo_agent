import json
from copy import deepcopy

from scripts.experiments.demo2_agenda_preflight import ARMS, FIXTURE, predict, schedule, score


def test_same_two_topics_different_join_needs():
    idx = {"X":{"apr"}, "Y":{"may"}}
    assert predict(["【X】甲","【Y】乙"],idx)["route"]=="isolated"
    assert predict(["【X】【Y】共同判断","【Y】乙"],idx)["route"]=="serial"
    assert predict(["【X】甲","【X】乙"],idx)["route"]=="full_history"
    assert predict(["【X】甲","乙"],idx)["reason"]=="unknown_topic"
    assert predict(["【Z】甲"],idx)["route"]=="full_history"


def test_lock_then_all_controls_no_route_repeated():
    tasks=json.loads(FIXTURE.read_bytes())["tasks"]
    choices={t["id"]:{"route":ARMS[i%3]} for i,t in enumerate(tasks)}
    order=schedule(tasks,choices)
    assert order[:len(tasks)]==[(t["id"],choices[t["id"]]["route"]) for t in tasks]
    assert len(set(order))==len(order)==len(tasks)*len(ARMS)


def test_strict_grade_preserves_values_but_rejects_missing_extra_duplicate_or_wrong_sources():
    task=json.loads(FIXTURE.read_bytes())["tasks"][-1]
    answer={"items":{k:{"value":opts[n],"refs":list(reversed(ids))}
            for (k,opts),(n,ids) in zip(task["fields"].items(),task["gold"],strict=True)}}
    assert score(task,answer)["passed"]
    k=next(iter(answer["items"]))
    for refs in ([],["A3"],["A3","B1","B1"],["A3","B1","B2"],["A2","B1"],"A3"):
        changed=deepcopy(answer)
        changed["items"][k]["refs"]=refs
        s=score(task,changed)
        assert all(s["values"].values()) and not s["passed"]
    assert not score(task,None)["passed"]
    answer["items"]["extra"]={}
    assert not score(task,answer)["passed"]
