from unittest.mock import patch

import pytest

from services.api.app.application import minutes_splitter as ms

READ = "核对《外卖商户BD岗位JD.docx》的学历要求，只摘录，不发送。"


@pytest.mark.asyncio
async def test_existing_minutes_list_imports_without_model_even_with_credentials():
    body = (
        "## 会议摘要\n- 整理会上讨论过的背景，不是任务。\n\n## 会议待办\n"
        f"- {READ}\n- 王同事负责通知供应商。\n- 待审批通过后再核对合同。\n"
        "- [x] 整理旧排期。\n## 逐字稿\n### 会后待办\n- 整理不能越界的另一个话题。"
    )
    with patch.object(ms.httpx, "AsyncClient", side_effect=AssertionError("model must not be called")):
        result = await ms.split_minutes(body, base_url="configured", api_key="configured", model="model")
    assert result.method == "rules" and result.listed_actions and result.listed_transcript
    assert [row.instruction for row in result.todos] == [READ]
    assert [row.source_quote for row in result.todos] == [f"- {READ}"]
    assert [row.reason for row in result.listed_review] == ["human", "conditional", "inactive"]


def test_duplicate_actions_do_not_get_a_guessed_origin():
    result = ms.split_by_rules(f"会议待办：\n1. {READ}\n2. {READ}")
    assert not result.todos
    assert [row.reason for row in result.listed_review] == ["duplicate", "duplicate"]


def test_mixed_action_and_wrapped_conditions_cannot_be_detached_as_drafts():
    result = ms.split_by_rules("## 会议待办\n- 整理供应商清单并发给采购组。\n- 核对账目。\n  待负责人确认后才能处理。")
    assert not result.todos
    assert [row.reason for row in result.listed_review] == ["human", "unclear"]
    assert result.listed_review[1].source_quote.endswith("待负责人确认后才能处理。")


def test_unresolved_correction_does_not_keep_a_stale_executable_item():
    result = ms.split_by_rules(f"## 会议待办\n- {READ}\n会末更正：刚刚第一条先不要做。")
    assert not result.todos
    assert [row.reason for row in result.listed_review] == ["unclear"]


def test_literal_markdown_example_is_not_an_action():
    result = ms.split_by_rules(f"## 会议待办\n```md\n- 整理示例一。\n- 整理示例二。\n```\n- {READ}")
    assert [row.instruction for row in result.todos] == [READ]
    assert result.listed_review[0].reason == "unclear"


def test_large_recognized_minutes_are_not_sent_to_legacy_model_path():
    big = "## 会议摘要\n" + "背景。" * 4000 + f"\n## 会议待办\n- {READ}"
    assert len(big) > ms.MAX_MINUTES_CHARS
    assert ms.split_by_rules(big).todos[0].instruction == READ
    with pytest.raises(ms.MinutesSplitError, match="6000"):
        ms.split_by_rules("背景。" * 4000)


def test_over_limit_actions_reject_whole_list_instead_of_dropping_some():
    items = "\n".join(f"- 整理第{i}份工作记录。" for i in range(ms.MAX_TODOS + 1))
    with pytest.raises(ms.MinutesSplitError, match="请分批粘贴"):
        ms.split_by_rules("会议待办：\n" + items)
