import pytest

from scripts.experiments.demo2_review_alert_replay import alerts, summarize


def test_alert_uses_field_values_and_unordered_refs_not_gold():
    first = {"交接日": {"value": "周二", "refs": ["S1", "S2"]}}
    assert not alerts(first, {"交接日": {"value": "周二", "refs": ["S2", "S1"]}}, True)
    short = {"交接日": {"value": "周二", "refs": ["S2"]}}
    assert not alerts(first, short, False)
    assert alerts(first, short, True) == ["交接日"]
    assert alerts(first, {"交接日": {"value": "周三", "refs": ["S1", "S2"]}}, False)
    with pytest.raises(ValueError):
        alerts(first, {}, True)


def test_wrong_field_on_bad_draft_is_not_localization():
    rows = [dict(alerts=["a"], errors=["b"]), dict(alerts=["b"], errors=[]),
            dict(alerts=[], errors=["a"]), dict(alerts=[], errors=[])]
    assert summarize(rows) == dict(n=4, flagged=2, caught=1, missed=1, false_alarm=1,
                                   errors_located=0, error_fields=2, flagged_fields=2)
