from copy import deepcopy
import json
from scripts.experiments.demo2_notice_transfer import CASES, decide, indicators, score
from scripts.experiments.demo2_notice_transfer_report import relaxed
from scripts.experiments.demo2_board_scope_transfer import assess, FIELDS, GOLD
from scripts.experiments.demo2_board_witness_audit import witnesses


def test_dates_do_not_flow_into_unmentioned_opening_or_competing_times():
    only={"sources":{"A":"新提交截止为2026年10月9日09时00分。"}}
    assert set(indicators(only))=={"提交截止"}
    competing={"extra":"数量","sources":{"A":"提交截止和开启原定2026年11月10日09时30分，顺延至2026年11月12日09时30分。"}}
    assert not indicators(competing)
    assert decide(competing,{})==["提交截止","开启"]


def test_schema_unknowns_and_reference_location_are_not_value_credit():
    c=next(c for c in json.loads(CASES.read_bytes()) if c["id"]=="luanzhou-electric")
    out={k:{"值":v[0],"据":v[1:]} for k,v in c["gold"].items()}
    assert score(out,c)["whole"]
    out["开启"]=out["提交截止"]
    assert score(out,c)["cells"][1]["unsupported"]
    out["提交截止"]={"值":"待核","据":[]}
    assert score(out,c)["cells"][0]["false_stop"]
    assert not score({"wrong":{}},c)["whole"]


def test_post_hoc_display_suffix_does_not_mask_changed_room_or_replace_history():
    draft={"会议室":{"值":"102室","据":["A"]},"开启":{"值":"102室","据":[]}}
    old=deepcopy(draft)
    assert relaxed(draft)=={"会议室":{"值":"102","据":["A"]},"开启":old["开启"]}
    assert draft==old
    assert relaxed({"会议室":{"值":"东102室"}})["会议室"]["值"]=="东102室"


def test_meeting_requires_source_authority_and_actual_quote():
    docs={s:"文件内容属实" for s in "ABC"}
    out={k:{"值":v,"来源":r,"引句":"内 容属实"} for k,(v,r) in zip(FIELDS,GOLD,strict=True)}
    assert assess(out,docs)["whole"]
    status=out[list(FIELDS)[2]]
    status["来源"]="C"
    assert not assess(out,docs)["whole"]
    status.update(值="已经通过",来源="B",引句="这句话不存在")
    result=assess(out,docs)
    assert result["early_approval"] and not result["fields"][list(FIELDS)[2]]["located"]


def test_duplicate_dates_are_not_resolved_and_table_offsets_preserve_row_number():
    date="股东大会召开日期：2025 年 11 月 17 日"
    lines=[date,date,"关于终止募投项目部分产线","2 资金专户管理的议案"]
    assert witnesses(lines)=={"meeting_date":None,"agenda_row":[3,4]}
