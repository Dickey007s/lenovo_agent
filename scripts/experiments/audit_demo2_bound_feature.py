"""Independently require frozen values and row anchors on both live feature runs."""
import argparse
import json
from pathlib import Path

from .audit_demo2_stage_review import load


EXPECTED = {
    "F04": ("F04 人工复核队列：用例总数：10；通过数：9；测试结论：有条件通过。",
            "F04 人工复核队列：Firefox 124 / Windows 10：兼容问题；Edge 122 / Windows 11：通过。",
            ("H6、I6、J6", "I7、H7"), ((2,6),(2,3,7))),
    "F12": ("F12 审核规则模板管理：用例总数：8；通过数：7；测试结论：有条件通过。",
            "F12 审核规则模板管理：Safari 17 / macOS 14：兼容问题；Edge 122 / Windows 11：通过。",
            ("H8、I8、J8", "K9、H9"), ((2,8),(2,3,9))),
}


def audit(path):
    frozen=load(path/"freeze.json")
    feature=frozen["feature"]
    a,b,coordinates,locators=EXPECTED[feature]
    run=load(path/"qa-snapshot.json")
    assert run["status"]=="completed" and run["topology_admission"]["mode"]=="single_controller"
    assert run["workflow"]["state"]["delegated_count"]==0 and not run["adaptive_reviews"]
    assert [e["event_name"] for e in run["events"]].count("analysis_target_bound")==1
    assert run["analysis_receipt"]["called"] and run["analysis_receipt"]["output_used"]
    assert run["result"]["follow_ups"]==[]
    findings=run["result"]["findings"]
    assert [f["fact_summary"] for f in findings]==[a,b]
    for i,f in enumerate(findings):
        refs=[q["file_ref"] for q in f["evidence_anchors"]]
        source=load(path/f"source-{i+1}.json")
        assert set(refs)=={source["file_ref"]}
        assert tuple(q["start"] for q in f["evidence_anchors"])==locators[i]
        assert f["evidence_anchors"][-1]["label"]==f"{feature} · {coordinates[i]}"
    assert load(path/"server-audit.json")["posts"]==[
        "/v1/harness/minutes/split","/v1/harness/runs","/v1/harness/runs"]
    return dict(feature=feature,calls=run["budget"]["model_calls_used"],adopted=[a,b],
                adjacent_calls=load(path/"hr-snapshot.json")["budget"]["model_calls_used"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",nargs="+",type=Path)
    a=p.parse_args()
    print(json.dumps([audit(path) for path in a.path],ensure_ascii=False,indent=2))
