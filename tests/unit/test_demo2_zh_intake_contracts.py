from scripts.experiments.demo2_intake_obligation_graph import decode, index, intake_score, locate_legacy, payload
from scripts.experiments.audit_demo2_zh_contracts import plan_score, proof
from scripts.experiments.demo2_zh_intake_contracts import binding


def records():
    return index({1:"议题1、甲\n会议结论：\n1、暂不同意。\n遗留问题：\n1、毕业时需要确认性能数据。",
                  2:"议题2、乙\n会议结论：\n1、暂不同意。\n遗留问题：\n1、补充对照--已补充"})


def item(k,when="现在",trigger=""):
    return {"id":k,"when":when,"trigger":trigger,"title":"核对材料"}


def test_rows_are_stable_and_topics_are_not_joined_by_repeated_decision():
    rows=records()
    assert binding({"source_quote":"暂不同意。"}, {1:"甲：暂不同意。",2:"乙：暂不同意。"})==[1,2]
    found,unbound=locate_legacy([{"source_quote":"暂不同意。"}],rows)
    assert found=={} and unbound==[0]
    assert payload(rows,"flat")["会议正文"].count("暂不同意。")==2
    assert len(payload(rows,"grouped")["逐议题原文"])==2


def test_source_condition_and_closed_item_gate():
    rows=records()
    assert set(decode({"items":[item("R03","届时","毕业时"),item("R06")]},rows)["accepted"])=={"R03"}
    assert decode({"items":[item("R03","届时","明年")]},rows)["rejected"]==["R03"]
    assert decode({"items":[item("R09")]},rows) is None
    assert decode({"items":[item("R03"),item("R03")]},rows) is None
    assert intake_score({"R03":"现在"},{"R03":"届时"})["premature"]==["R03"]


def test_action_proof_is_in_source_and_not_a_model_invented_document():
    rows=records()
    hit=proof(rows["R03"])
    assert rows["R03"]["text"][hit["start"]:hit["end"]]==hit["text"]
    assert proof(rows["R02"]) is None and proof(rows["R06"]) is None
    assert proof(dict(kind="遗留问题：",text="1、增加新的处理模块。")) is None


def test_need_for_data_is_not_data_and_wrong_categorical_tag_fails_separately():
    g={"groups":[["性能"]],"material":"实测记录"}
    p={"subject":"性能","checks":["检查性能结果"],"status":"待补业务资料","materials":["会议原文"]}
    assert plan_score(p,g)==dict(concepts=True,materials=False,status=True,passed=False)
    p["materials"]=["实测记录"];assert plan_score(p,g)["passed"]
    p["status"]="可据现有材料交付";assert not plan_score(p,g)["passed"]
