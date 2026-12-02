from copy import deepcopy
import pytest

from services.api.app.application.readonly_feature_extract import (
    FUNCTION, MATRIX, FeatureBindingError, bind_feature, requested_feature,
)
from services.api.app.application.harness_runtime import (
    HarnessFinding, HarnessModelError, HarnessPlan, HarnessPlanUnit, HarnessRuntime, HarnessTaskResult,
)

ASK=("核对甲功能（F27）：从《功能测试报告.xlsx》摘录用例总数、通过数和功能测试结论；"
     "从《线上兼容环境测试报告.xlsx》摘录 Firefox 124 / Windows 10、Edge 122 / Windows 11 两格的结果。"
     "分别附行列依据，不推断上线批准。")


def file(name, lines):
    return dict(display_label=name,file_ref=name,display_group="产品管理",kind="table",
                columns=list("ABCDEFGH"[:len(lines[0][1])]),total_rows=len(lines),
                rows=[dict(row_number=n,values=list(v)) for n,v in lines],truncated=False)


def files():
    return [
        file(FUNCTION,[(2,["功能编号","功能名称","通过数","测试结论","用例总数"]),
                       (8,["F04","无关行","10","通过","10"]),(9,["F27","甲功能","4","有条件通过","5"])]),
        file(MATRIX,[(2,["","","Edge 122","Firefox 124","Firefox 124"]),(3,["","","Windows 11","macOS 14","Windows 10"]),
                     (7,["F27","甲功能","通过","通过","兼容问题"]),(12,["F04","无关行","通过","通过","通过"])]),
    ]


def test_bound_extraction_uses_requested_id_and_both_environment_headers():
    a,b=bind_feature(requested_feature(ASK),files())
    assert a.fact=="F27 甲功能：用例总数：5；通过数：4；测试结论：有条件通过。"
    assert "Windows 10：兼容问题" in b.fact and "Windows 11：通过" in b.fact
    assert [x["row_number"] for x in a.projection["rows"]]==[2,9]
    assert b.quotes[-1][1]=="F27 · E7、C7"
    assert b.projection["rows"][1]["values"][-2:]==["Windows 10","Windows 11"]
    assert "macOS 14" not in repr(b.projection)


def test_does_not_interpret_an_expanded_or_different_request_as_fixed_extraction():
    assert requested_feature(ASK+"再作上线决议。") is None
    assert requested_feature(ASK.replace("用例总数、通过数和功能测试结论","所有总数")) is None


@pytest.mark.parametrize("failure",["missing-os","missing-file","ambiguous-row","wrong-name","truncated"])
def test_uncertain_binding_fails_closed(failure):
    args=files()
    if failure=="missing-os":
        args[1]["rows"][1]["values"][4]=""
    if failure=="missing-file":
        args.pop()
    if failure=="ambiguous-row":
        duplicate=deepcopy(args[0]["rows"][-1])
        duplicate["row_number"]=30
        args[0]["rows"].append(duplicate)
        args[0]["total_rows"]+=1
    if failure=="wrong-name":
        args[1]["rows"][2]["values"][1]="乙功能"
    if failure=="truncated":
        args[0]["truncated"]=True
    with pytest.raises(FeatureBindingError):
        bind_feature(requested_feature(ASK),args)


def test_model_cannot_replace_expected_values_or_publish_unchecked_prose():
    cards=bind_feature(requested_feature(ASK),files())
    unit=HarnessPlanUnit(unit_id="u", title="test", objective=ASK, input_file_refs=[c.ref for c in cards], tool="table.inspect")
    plan=HarnessPlan(summary="test",selection_reason="test",units=[unit])
    candidate=HarnessTaskResult(summary="全表合计不应发布",follow_ups=["未经核对的建议"],
        findings=[HarnessFinding(plan_unit_id="u",title="test",detail="错误的其他行",fact_summary=c.fact,file_refs=[c.ref])
                  for c in cards])
    engine=HarnessRuntime.__new__(HarnessRuntime)
    units=engine._feature_units(plan,cards)
    confirmed=engine._adopt_feature_extraction(candidate,units,cards,object())
    assert "全表" not in confirmed.summary and not confirmed.follow_ups
    assert [f.detail for f in confirmed.findings]==[c.fact for c in cards]
    assert confirmed.findings[1].evidence_quotes[-1].label=="F27 · E7、C7"
    candidate.findings[0].fact_summary=candidate.findings[0].fact_summary.replace("用例总数：5","用例总数：50")
    with pytest.raises(HarnessModelError,match="绑定功能"):
        engine._adopt_feature_extraction(candidate,units,cards,object())
    plan.units=[unit.model_copy(update={"input_file_refs":[c.ref],"unit_id":f"u{i}"}) for i,c in enumerate(cards)]
    assert engine._feature_units(plan,cards)=={cards[0].ref:"u0",cards[1].ref:"u1"}
    plan.units[1].input_file_refs=[cards[0].ref]
    with pytest.raises(FeatureBindingError,match="唯一归属"):
        engine._feature_units(plan,cards)
