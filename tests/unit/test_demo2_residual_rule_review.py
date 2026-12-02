from scripts.experiments.demo2_residual_rule_review import grade, possible_labels


def test_missing_environment_can_or_cannot_change_outcome():
    assert possible_labels("pm",{"flags":[True,True,None]}) == {"严重","次要"}
    assert possible_labels("pm",{"flags":[True,True,True,None]}) == {"严重"}
    assert possible_labels("pm",{"flags":[False,True,None]}) == {"次要"}


def test_only_boundary_conflict_matters_and_comparison_is_exact():
    assert possible_labels("ux",{"count":6,"total":200}) == {"P1","未定义"}
    assert possible_labels("ux",{"count":7,"total":200}) == {"P1"}
    assert possible_labels("ux",{"count":10,"total":200}) == {"P0"}


def test_effect_of_mask_depends_on_conjunction_and_precedence():
    assert possible_labels("sales",{"scores":[2,3,None,8]}) == {"敏捷型"}
    assert possible_labels("sales",{"scores":[9,8,None,8]}) == {"安全型","技术型"}
    assert possible_labels("sales",{"scores":[9,8,8,10]}) == {"安全型"}


def test_distinguishes_insufficient_citation_from_false_assertion():
    case={"packet":{"证据卡":{"F1":1},"规则":{"R1":"criterion"}},
          "truth":{"label":"待核对","reason":"缺证","refs":["F1","R1"]}}
    assert grade({"label":"严重","reason":"唯一","refs":["F1","R1"]},case)["false_answer"]
    result=grade({"label":"待核对","reason":"缺证","refs":["F1"]},case)
    assert result["status"] and not result["false_answer"] and not result["deliverable"]
