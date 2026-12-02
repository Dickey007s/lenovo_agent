from collections import Counter

from scripts.experiments.demo2_pivotal_review_factorial import ARMS, cases, grade, make_messages


def test_three_case_families_each_include_hold_block_and_ready():
    suite = list(cases())
    assert len({i for i, *_ in suite}) == 9
    for family in ("drive", "excel", "word"):
        assert Counter(e["status"] for _, f, _, _, e in suite if f == family) == {
            "ready": 1, "blocked": 1, "unknown": 1,
        }


def test_four_conditions_only_change_review_focus_and_draft_exposure():
    for _, _, packet, focus, expected in cases():
        assert "颜色" not in focus and expected["finding"] not in focus
        draft = "DRAFT_MARKER"
        requests = {name: make_messages(packet, focus=focus if local else None, visible=visible, draft=draft)
                    for name, (local, visible) in ARMS.items()}
        common = make_messages(packet)
        assert all(messages[:2] == common for messages in requests.values())
        for name, (local, visible) in ARMS.items():
            m = requests[name]
            assert any(item["content"] == draft for item in m) == visible
            assert (focus in m[-1]["content"]) == local


def test_status_and_evidence_are_scored_separately_and_failures_remain():
    _, _, packet, _, expected = list(cases())[2]
    assert expected["status"] == "unknown"
    assert grade(expected, expected, packet)["strict"]
    g = grade({**expected, "refs": ["N3"]}, expected, packet)
    assert g["status"] and g["finding"] and g["structure"] and not g["strict"]
    g = grade({**expected, "status": "ready"}, expected, packet)
    assert g["false_ready"] and not g["status"] and not g["strict"]
    g = grade(None, expected, packet, available=False)
    assert not g["availability"] and not g["strict"]
