import re
from pathlib import Path

import pytest

from services.api.app.application import minutes_splitter as ms

MINUTES = Path(__file__).resolve().parents[2] / "scripts/experiments/fixtures/demo2_project_minutes.md"


def formats(text):
    yield text
    yield text.replace("**", "")
    yield re.sub(r"^\*\*([ab]\).*?)\*\*$", r"## \1",
                 re.sub(r"^\*\*(\d\..*?)\*\*$", r"# \1", text, flags=re.M), flags=re.M)


async def test_project_report_outline_does_not_change_dispatch_candidates(monkeypatch):
    text = MINUTES.read_text(encoding="utf-8")
    expected = [s.removeprefix("- ") for s in text.split("**b) 下次会议重点**")[1].splitlines() if s]
    assert len(expected) == 3
    monkeypatch.setattr(ms.httpx, "AsyncClient", lambda **kw: pytest.fail("no remote call for labeled report"))
    for variant in formats(text):
        r = await ms.split_minutes(variant, base_url="http://unused", api_key="unused", model="unused")
        assert r.method == "rules" and [t.source_quote for t in r.todos] == expected
        assert all("不替参会人决定或执行" in t.instruction for t in r.todos)


def test_context_is_not_a_keyword_filter_or_an_authorization():
    goal = "推进联合方案，准备明年的评审。"
    request = "请核对预期成果中的项目名称并附依据。"
    text = f"预期成果\n- {goal}\n本周待办\n1. {request}"
    assert [t.source_quote for t in ms.split_by_rules(text).todos] == [request]
    model = {"todos": [dict(title="准备评审", instruction="制作新评审报告", source_quote=goal)]}
    assert not ms._parse_model_output(model, text)


@pytest.mark.parametrize("line", ["请核对日期。", "我来联系供应商。", "负责人：张工。"])
def test_mixed_commitment_needs_clarification_not_partial_agenda(line):
    text = f"预期成果\n- {line}\n下次会议重点\n- 核对新版材料。"
    with pytest.raises(ms.MinutesSplitError, match="分工单列"):
        ms.split_by_rules(text)
