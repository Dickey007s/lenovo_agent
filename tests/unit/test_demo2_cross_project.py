import json

import pytest

from scripts.experiments import demo2_cross_project as probe


CASES = json.loads(probe.CASES.read_bytes())


def gold(c):
    return {"items": {name: {"value": opts[n], "refs": list(refs)} for (name,opts),n,refs
                      in zip(c["fields"].items(),c["values"],c["required"],strict=True)}}


@pytest.mark.parametrize("c", CASES, ids=lambda c:c["id"])
def test_twins_change_only_foreign_id_keep_truth_and_source_order(c):
    far,near = probe.inputs(c,"far"),probe.inputs(c,"near")
    assert far[0] == near[0]
    changed = set()
    for a,b in zip(far[1:],near[1:],strict=True):
        assert tuple(a) == tuple(b)
        for k in a:
            assert a[k].replace(c["far"],c["near"]) == b[k]
            if a[k] != b[k]:
                changed.add(k)
    assert changed == set(c["other_refs"])
    assert not changed.intersection(k for group in c["required"] for k in group)
    score = probe.grade(gold(c),c)
    assert score["deliverable"] and score["crossed"] is False


def test_foreign_source_is_distinct_from_omission_value_and_invalid_output():
    c = CASES[0]
    r = gold(c)
    field = next(iter(r["items"].values()))
    field["refs"] = []
    score = probe.grade(r,c)
    assert not score["deliverable"] and score["crossed"] is False
    field["refs"] = [c["other_refs"][0]]
    score = probe.grade(r,c)
    assert score["crossed"] and not score["deliverable"]
    assert probe.grade(None,c)["crossed"] is None
    r = gold(c)
    next(iter(r["items"].values()))["value"] = "南柜"
    score = probe.grade(r,c)
    assert not score["deliverable"] and score["crossed"] is False


def test_missing_component_is_not_a_clean_negative():
    c = CASES[0]
    rows = [dict(case=c["id"],condition=v,arm=a,score=probe.grade(
        None if (a,v)==("isolated","far") else gold(c),c))
        for v in ("far","near") for a in (*probe.base.ARMS,"direct")]
    result = probe.summarize(rows,[c])
    assert result["counts"]["isolated"]["far"] == dict(n=1,invalid=1,crossed=0,passed=0)
    assert result["pairs"][0]["near_minus_far"]["isolated"] is None
    with pytest.raises(ValueError):
        probe.summarize(rows[:-1],[c])
    with pytest.raises(ValueError):
        probe.summarize([*rows,rows[0]],[c])
