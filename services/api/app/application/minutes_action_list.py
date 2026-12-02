"""Bounded intake of already listed actions in a pasted meeting note."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

_MARKDOWN = re.compile(r"^\s*(#{1,6})[ \t]+(.+?)\s*#*\s*$")
_BULLET = re.compile(r"^(?:[-*+•][ \t]+|\d{1,3}[.、)）][ \t]*)(.*\S)\s*$")
_CHECKBOX = re.compile(r"^\[([ xX])\][ \t]+(.+)$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_ACTIONS = {"会议待办", "会后待办", "会后行动项", "会议待办事项", "待办事项", "行动项"}
_CONTEXT = {"会议主题", "会议摘要", "主题摘要", "会议纪要", "智能纪要", "元宝纪要", "核心结论", "时间轴", "逐字稿", "会议逐字稿"}
_READ = re.compile(r"^(?:请\s*)?(?:核对|核实|摘录|整理|汇总|对比|梳理|检查|列出|阅读)")
_OWNER = re.compile(r"^(?:由.{1,24}(?:负责|承接)|负责人\s*[:：]|@)|(?:[（(，,；;]|\s)\s*(?:负责人|责任人)\s*[:：]")
_EXTERNAL = re.compile(r"发送|发给|通知|联系|付款|转账|发布|上线|审批|签署|开通|修改|更新|删除|提交|预约|安装|执行|上传|下载|发邮件")
_NEGATIVE = re.compile(r"(?:不要|不得|无需|不|禁止)(?:实际)?(?:发送|发给|通知|联系|付款|转账|发布|上线|审批|签署|开通|修改|更新|删除|提交|预约|安装|执行|上传|下载|发邮件)")
_CONDITION = re.compile(r"^(?:如果|若|待[^。]{1,70}(?:后|再)|等[^。]{1,70}(?:后|再)|建议|计划|拟)|(?:后再|后才|才可|必要时|视情况|有条件|待确认|以后再|前提是|暂缓)")
_INACTIVE = re.compile(r"^(?:[【\[])?(?:已完成|已办结|已取消|已撤回|已撤销|撤回|取消|不再办理)(?:[】\]：:\s]|$)|(?:[（(]\s*已(?:完成|取消|撤回)\s*[）)]\s*$)")
_CORRECTION = re.compile(r"^(?:会末更正|最终更正|更正待办|撤销待办|待办更正|已取消事项|已撤回事项)(?:\s*[:：]|$)")
_NONE = {"无", "暂无", "无待办", "暂无待办"}


Disposition = Literal["draft", "human", "conditional", "inactive", "unclear"]


@dataclass(frozen=True)
class ListedAction:
    quote: str
    body: str
    disposition: Disposition


@dataclass(frozen=True)
class ActionList:
    rows: list[ListedAction]
    has_transcript: bool


def _heading(line: str) -> tuple[int, str] | None:
    markdown = _MARKDOWN.match(line)
    label = (markdown[2] if markdown else line.strip()).strip().strip("*").strip().rstrip("：:").strip()
    if markdown or label in _ACTIONS | _CONTEXT or _CORRECTION.match(label):
        return (len(markdown[1]) if markdown else 1, label)
    return None


def _disposition(body: str) -> Disposition:
    if _INACTIVE.search(body):
        return "inactive"
    if _CONDITION.search(body):
        return "conditional"
    if _OWNER.search(body) or _EXTERNAL.search(_NEGATIVE.sub("", body)):
        return "human"
    return "draft" if _READ.match(body) and len(body) >= 5 else "unclear"


def parse_action_list(text: str) -> ActionList | None:
    lines = []
    headings = []
    literal = []
    fenced = ""
    opaque_depth = None
    for line in text.splitlines():
        if match := _FENCE.match(line):
            if not fenced:
                fenced = match[1]
            elif match[1][0] == fenced[0] and len(match[1]) >= len(fenced) and not match[2].strip():
                fenced = ""
            lines.append(line)
            headings.append(None)
            literal.append(True)
            continue
        heading = _heading(line) if not fenced else None
        if opaque_depth is not None and (not heading or heading[0] > opaque_depth):
            continue
        opaque_depth = heading[0] if heading and heading[1] in {"逐字稿", "会议逐字稿", "时间轴"} else None
        lines.append(line)
        headings.append(heading)
        literal.append(bool(fenced))
    context = {heading[1] for heading in headings if heading}
    if not any(label in context for label in _ACTIONS - {"待办事项", "行动项"}) and not (
        context & _CONTEXT and context & {"待办事项", "行动项"}
    ):
        return None

    rows: list[ListedAction] = []
    depth = None
    item: list[str] = []
    is_bullet = False
    unresolved_correction = any(heading and _CORRECTION.match(heading[1]) for heading in headings)

    def flush() -> None:
        if not item:
            return
        quote = "\n".join(item).strip()
        bullet = _BULLET.fullmatch(quote) if is_bullet and len(item) == 1 else None
        body = bullet[1].strip() if bullet else quote
        checked = _CHECKBOX.fullmatch(body)
        if checked:
            body = checked[2]
        if body.rstrip("。") not in _NONE:
            kind = _disposition(body) if bullet and not unresolved_correction else "unclear"
            if checked and checked[1].lower() == "x":
                kind = "inactive"
            rows.append(ListedAction(quote, body, kind))
        item.clear()

    for line, heading, in_fence in zip(lines, headings, literal, strict=True):
        if heading and (heading[1] in _ACTIONS or heading[1] in _CONTEXT or depth is None or heading[0] <= depth):
            flush()
            depth = heading[0] if heading[1] in _ACTIONS else None
        elif depth is not None and line.strip():
            if not in_fence and _BULLET.fullmatch(line.strip()) and not line.startswith(("  ", "\t")):
                flush()
                is_bullet = True
            elif not item:
                is_bullet = False
            item.append(line)
    flush()
    return ActionList(rows, bool(context & {"逐字稿", "会议逐字稿"}))
