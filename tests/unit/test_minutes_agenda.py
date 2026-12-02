import pytest

from services.api.app.application import minutes_splitter as ms


TEXT = """评审会议纪要
议题1、采购资料复核
会议结论：
1、暂不同意增加预算。
遗留问题：
1、核对首批报价与已有采购清单。
2、验收时需要确认设备清单是否一致。
3、发送正式批准邮件。
4、整理变更记录。--已办结
"""


def test_only_current_evidence_enters_the_list():
    result = ms.split_by_rules(TEXT)
    assert len(result.todos) == 1 and not result.is_multi
    assert result.todos[0].source_quote == "1、核对首批报价与已有采购清单。"
    assert "采购资料复核" in result.todos[0].instruction
    check, = result.deferred_checks
    assert check.trigger_quote == "验收时" and check.source_quote in TEXT and check.topic_quote in TEXT
    assert "instruction" not in check.model_dump()


def test_model_cannot_promote_a_gate_or_an_operational_decision():
    rows = ms._agenda_rows(TEXT, ms._current_sections(TEXT))
    result = ms._agenda_result(rows, {"current":list(rows), "later":[]})
    assert len(result.todos) == len(result.deferred_checks) == 1
    assert result.method == "model"
    assert not ms._agenda_result(rows, {"current":[], "later":[]}).todos
    with pytest.raises(ValueError):
        ms._agenda_result(rows, {"current":["invented"], "later":[]})


@pytest.mark.parametrize("extra",["未编号的后记：不要做前面那项。","5、负责人：采购。","5、将前两项合并为一份。"])
def test_complicated_scope_is_not_silently_discarded(extra):
    with pytest.raises(ms.MinutesSplitError):
        ms.split_by_rules(TEXT + extra)


def test_same_topic_checks_over_the_limit_do_not_silently_disappear():
    text="议题1、外部资料\n遗留问题：\n"+"\n".join(f"{i}、核对第{i}份资料。" for i in range(1,10))
    with pytest.raises(ms.MinutesSplitError):
        ms.split_by_rules(text)


@pytest.mark.parametrize("verb", ["核对名单后立即发送邮件。", "整理资料并协助付款。"])
def test_joined_external_action_is_not_a_read_only_delivery(verb):
    assert not ms.split_by_rules("议题1、财务事项\n遗留问题：\n1、" + verb).todos


def test_unknown_agenda_layout_never_falls_back_to_numbered_decisions():
    text = "议题一：预算讨论\n议题结论：\n1、同意增加预算。\n2、已完成修改。\n遗留问题：\n序号 金额 责任人"
    with pytest.raises(ms.MinutesSplitError,match="未启动任务"):
        ms.split_by_rules(text)


FOLLOWUP = "由小林负责核对报价并交差异表。"
SECOND = "由小林负责整理年度材料清单。"
TABLE = "\n遗留问题：\n序号\n遗留问题描述\n完成时间\n责任人\n"


def table_row(n, body, owner="小林"):
    return f"{n}\n\n{body}\n\n2026.11.28\n\n{owner}\n"


def agenda(body):
    return "议题一：采购材料\n议题结论：\n" + body + TABLE


def test_same_deliverable_keeps_two_locatable_quotes_but_counts_once():
    text = agenda(f"1、{FOLLOWUP}\n2、{SECOND}") + table_row(1,FOLLOWUP) + table_row(2,SECOND)
    result = ms.split_by_rules(text)
    assert not result.todos and not result.deferred_checks
    assert [len(n.quotes) for n in result.human_followups] == [2,2]
    for i, (n, body) in enumerate(zip(result.human_followups,[FOLLOWUP, SECOND],strict=True), 1):
        assert n.quotes[0]==f"{i}、{body}"
        assert all(text.count(q)==1 for q in n.quotes)


def test_matched_handoff_excluded_even_if_model_promotes_all_rows():
    text = agenda(f"1、{FOLLOWUP}\n2、整理上次采购的预算分析记录。") + table_row(1,FOLLOWUP)
    rows = ms._agenda_rows(text, ms._current_sections(text))
    result = ms._agenda_result(rows,{"current":list(rows),"later":[]})
    assert len(result.human_followups)==len(result.todos)==1
    assert FOLLOWUP not in result.todos[0].instruction
    assert "预算分析记录" in result.todos[0].instruction


@pytest.mark.parametrize("table", [
    table_row(1,FOLLOWUP,owner="小赵"),
    table_row(1,FOLLOWUP).rsplit("小林",1)[0],
    table_row(1,FOLLOWUP) + table_row(2,FOLLOWUP),
])
def test_ambiguous_or_incomplete_handoff_cannot_become_task(table):
    with pytest.raises(ms.MinutesSplitError,match="未启动任务"):
        ms.split_by_rules(agenda(f"1、{FOLLOWUP}") + table)


def test_unmatched_table_with_plausible_current_overlap_needs_clarification():
    with pytest.raises(ms.MinutesSplitError,match="未能对应正文"):
        ms.split_by_rules(agenda("1、核对报价并交差异表。") + table_row(1,"整理报价差异表。"))


def test_table_cannot_pick_a_topic_if_exact_body_occurs_twice():
    content = f"1、{FOLLOWUP}\n议题二：年度复核\n议题结论：\n1、{FOLLOWUP}"
    with pytest.raises(ms.MinutesSplitError,match="未启动任务"):
        ms.split_by_rules(agenda(content) + table_row(1,FOLLOWUP))
