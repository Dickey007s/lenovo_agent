"""Replay explicit assistant adjudications of the fixed 73-item review queue.

This is not independent human labeling. Original experiments remain unchanged.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.experiments.run_demo2_manifest_pilot import source_contexts

ROOT = Path(__file__).resolve().parents[2]
QUEUE = ROOT / "outputs/research/demo2-citation-review-queue-20261117.json"
OUT = ROOT / "outputs/research/demo2-citation-assistant-review-20261119.json"

# These IDs were checked against the full JD: the education exception is omitted.
QUALIFIER_OMISSIONS = {5, 13, 26, 33, 43, 46, 54, 70, 73}
GENERIC_COVERAGE_ONLY = {34}
ONBOARDING_IDS = {11, 39, 67}


def section_anchors(source: str, facts: list[str]) -> list[dict]:
    """Attach exact source sections as review evidence, not generated proof."""
    lines = source.splitlines()
    selected: set[int] = set()
    for fact in facts:
        if any(word in fact for word in ("职位", "该职位")):
            selected.update((0, 2))
        if any(word in fact for word in ("岗位职责", "职责覆盖", "职责涵盖")):
            selected.update(range(3, 8))
        if any(word in fact for word in ("任职", "学历", "核心素质", "沟通", "抗压", "数据敏感", "行业理解")):
            selected.update(range(9, 14))
        if fact.startswith("要求") or fact.startswith("对餐饮"):
            selected.update(range(9, 14))
        if "加分" in fact:
            selected.update(range(15, 18))
        if any(word in fact for word in ("福利", "薪资", "成长", "晋升")):
            selected.update((19, 20))
    if not selected:
        raise ValueError("Unmapped JD review fact")
    return [{"line_1based": i + 1, "quote": lines[i]} for i in sorted(selected)]


def table_anchors(source: str) -> list[dict]:
    table = json.loads(source)
    columns, row = table["columns"], table["row"]
    if len(columns) != len(row["values"]):
        raise ValueError("Column/value mismatch")
    return [
        {"row_number": row["row_number"], "column_1based": i + 1,
         "field": field, "value": value}
        for i, (field, value) in enumerate(zip(columns, row["values"], strict=True))
    ]


def review(record: dict, sources: dict[str, str]) -> dict:
    number = int(record["review_id"].split("-")[1])
    source = sources[record["source_ref"]]
    is_jd = record["source_ref"] == "forte-19b5a93516d24611"
    anchors = section_anchors(source, record["facts"]) if is_jd else table_anchors(source)
    if number in QUALIFIER_OMISSIONS:
        fact_verdict = "qualification_omitted"
        fact_reason = "学历被概括为大专要求，但省略原文优秀者可放宽；不能当作完整要求。"
    elif number in GENERIC_COVERAGE_ONLY:
        fact_verdict = "coverage_only_summary"
        fact_reason = "只列要求类别，没有给出字段内容；不能代表任务要求覆盖完成。"
    else:
        fact_verdict = "source_supported_summary"
        fact_reason = "本条摘要在完整来源中有对应内容；不代表任务完整性或业务决策正确。"
    if number in ONBOARDING_IDS:
        citation_verdict = "ambiguous"
        citation_reason = "旧引用包含第14行所有值但缺列名；配合完整表结构可核对，独立窗口不充分。"
    else:
        citation_verdict = "rejected"
        citation_reason = "旧引用未覆盖该条全部事实，或为空；完整来源中的修正依据另列，不能追认旧引用通过。"
    if record["anchor_strength"] == "unresolved":
        failure_kind = "locator_false_negative"
    elif not is_jd and number not in ONBOARDING_IDS:
        failure_kind = "table_window_missing_field_value_relation"
    elif number in ONBOARDING_IDS:
        failure_kind = "table_values_without_headers"
    else:
        failure_kind = "one_anchor_for_multiple_claims"
    return {
        **record,
        "assistant_review_status": "reviewed",
        "human_review_status": "pending",
        "reviewer_kind": "assistant_source_comparison",
        "fact_verdict": fact_verdict,
        "fact_reason": fact_reason,
        "citation_verdict": citation_verdict,
        "citation_reason": citation_reason,
        "failure_kind": failure_kind,
        "replacement_evidence": anchors,
        "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "runtime_adopted": False,
    }


def main() -> None:
    original = json.loads(QUEUE.read_text(encoding="utf-8"))
    sources = source_contexts()
    records = [review(record, sources) for record in original["records"]]
    assert len(records) == 73
    assert len({record["review_id"] for record in records}) == 73
    output = {
        "date": "2026-11-19",
        "review_type": "assistant_adjudication_not_human_validation",
        "input_sha256": hashlib.sha256(QUEUE.read_bytes()).hexdigest(),
        "source_boundary": "Current deterministic previews; historical source hashes were not saved in V3.",
        "summary": {
            "reviewed": len(records),
            "citation_verdicts": dict(Counter(r["citation_verdict"] for r in records)),
            "fact_verdicts": dict(Counter(r["fact_verdict"] for r in records)),
            "failure_kinds": dict(Counter(r["failure_kind"] for r in records)),
            "human_validated": 0,
            "evidence_precision": None,
            "precision_boundary": "Selected weak cases only; assistant review is not an independent gold standard.",
        },
        "records": records,
    }
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(output["summary"], ensure_ascii=False, indent=2))
    print(OUT)


if __name__ == "__main__":
    main()
