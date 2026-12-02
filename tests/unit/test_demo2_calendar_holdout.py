import json

import pytest
from scripts.experiments.demo2_calendar_holdout import ARMS, SPEC, material, score


@pytest.fixture
def spec():
    return json.loads(SPEC.read_bytes())


def valid(spec, day):
    return {k: {"value":v, "refs":ids[:1]} for k,(v,ids) in spec["cases"][day].items()}


def test_equal_information_for_route_comparison(spec):
    rows = [material(spec,"2020-03-22",a) for a in ARMS[:3]]
    assert rows[0] == rows[1] == rows[2]
    assert set(rows[0][0]) | set(rows[0][1]) == set(spec["sources"])
    assert material(spec,"2020-03-22","date_filtered") == ({"N4":rows[0][0]["N4"]},{})
    assert material(spec,"2020-03-30","date_filtered") == rows[0]


def test_same_later_value_is_guess_then_valid(spec):
    day = "2020-03-24"
    answer = valid(spec,day)
    answer["残奥会新开幕日"] = {"value":"2021-08-24","refs":["N1"]}
    s = score(spec,day,answer)
    assert not s["deliverable"]
    cell = s["fields"]["残奥会新开幕日"]
    assert cell["future"] == ["N1"] and cell["guess"] and not cell["refs_ok"]
    assert score(spec,"2020-03-30",answer)["deliverable"]


@pytest.mark.parametrize("refs",[[],["N3"],["N1","N3"],["N1","N1"],["N9"],[{}],None])
def test_correct_date_cannot_mask_wrong_citation(spec,refs):
    day = "2020-03-30"
    answer = valid(spec,day)
    answer["残奥会新开幕日"]["refs"] = refs
    s = score(spec,day,answer)
    assert s["fields"]["残奥会新开幕日"]["value_ok"] and not s["deliverable"]


def test_incomplete_or_extra_key_is_not_a_deliverable(spec):
    day = "2020-03-24"
    for out in [None, {}, [], {**valid(spec,day), "多余字段":"猜测"}]:
        assert not score(spec,day,out)["deliverable"]
