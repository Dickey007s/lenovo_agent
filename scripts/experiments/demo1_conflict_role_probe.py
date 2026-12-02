"""Counterfactual audit: hold the human request fixed, vary quotation content/role."""
import json

from services.api.app.application.harness_runtime import HarnessTaskResult
from .demo1_handoff_stop_audit import REFS, check_output, inputs, materials


def probe():
    result = {}
    for key,case in materials().items():
        _,_,files = inputs(case)
        record = files[1]["text"].splitlines()[0]
        for tag,role,quote in [
            ("literal_contradiction","contradiction",record),
            ("literal_observation","observed",record),
            ("body_contradiction","contradiction",record.split("：",1)[-1]),
        ]:
            finding=dict(title="日期核对",detail="两份记录所载日期需要核对。",file_refs=REFS,
                evidence_quotes=[dict(file_ref=REFS[0],role="expected",label="原排期",quote=case[1]),
                                 dict(file_ref=REFS[1],role=role,label="交接记录",quote=quote)],
                review=dict(requires_human_decision=True,question="采用哪个日期？",why_human="两份记录的日期不同。",
                    options=[dict(option_id=k,label=d,meaning="采用"+d,agent_next_step="记录口径",
                        next_instruction="核对交接记录。") for k,d in [("A","周二"),("B","周三")]],
                    recommended_option_id="A",recommendation_reason="测试用候选，不是业务建议。",
                    after_confirmation="仅核对交接，不改文件。"))
            checked=check_output(HarnessTaskResult(summary="核对中文版交接。",findings=[finding]),files)
            result[f"{key}/{tag}"] = dict(human_question=checked["has_business_question"],
                status=checked["findings"][0]["locations"][1]["status"])
    return result


if __name__=="__main__":
    print(json.dumps(probe(),ensure_ascii=False,indent=2))
