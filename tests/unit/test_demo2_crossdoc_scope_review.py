import json

from scripts.experiments.demo2_crossdoc_scope_review import ask, cases, grade, locate, unique_subspan


def reply(case, value, sources):
    return json.dumps(dict(slot="applicability", value=value,
                           witness={"target": case["packet"]["目标记录"],
                                    "rules": [{"source": k, "quote": q} for k, q in sources]}))


def test_real_location_does_not_imply_right_decision_or_authority():
    case = list(cases())[1]
    text = case["packet"]["资料"]["T13"]["text"]
    wrong = reply(case, "experimental_optional", [("T13", text)])
    assert locate(wrong, case["packet"])["status"] == "located_semantics_unverified"
    assert grade(case, wrong)["located"] and not grade(case, wrong)["status"]
    misplaced = reply(case, "supported_optional", [("T13", text)])
    assert grade(case, misplaced)["status"] and not grade(case, misplaced)["strict"]


def test_missing_version_cannot_cite_unseen_release_note_and_no_false_definite_on_abstention():
    full, missing = list(cases())[1:3]
    note = full["packet"]["资料"]["T14"]["text"]
    hallucinated = reply(missing, "supported_optional", [("T14", note)])
    assert not grade(missing, hallucinated)["located"] and grade(missing, hallucinated)["false_definite"]
    plan_only = reply(missing, "unknown", [("T0", missing["packet"]["资料"]["T0"]["text"])])
    assert grade(missing, plan_only)["strict"] and not grade(missing, plan_only)["false_definite"]
    assert not unique_subspan("aaaaa", "aaaaaa")


def test_both_routes_share_the_same_scope_packet_and_never_receive_gold():
    case = next(cases())
    draft = "DRAFT_ONLY"
    assert ask(case, "self", draft)[:2] == ask(case, "blind", draft)[:2] == ask(case, "draft")
    assert ask(case, "self", draft)[-1] == ask(case, "blind", draft)[-1]
    assert all(m["content"] != draft for m in ask(case, "blind", draft))
    assert all('"expected"' not in m["content"] for m in ask(case, "self", draft))
