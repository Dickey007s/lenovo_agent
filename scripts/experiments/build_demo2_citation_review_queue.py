"""Build a human-review queue for weak and unresolved Demo2 citations."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]


def priority(record: dict[str, Any]) -> str:
    if record["anchor_strength"] == "unresolved":
        return "P0"
    if record["family_id"] == "branch_summary" or record["evidence_fact_coverage"] < 0.5:
        return "P1"
    return "P2"


def action(record: dict[str, Any]) -> str:
    if record["anchor_strength"] == "unresolved":
        return "补充字段和值的联合来源定位；在人工确认前不得采用。"
    if record["source_ref"] == "forte-8691e8a3837debd3":
        return "核对科目、客商、方向和金额是否来自同一行。"
    if record["source_ref"] == "forte-48f4a8c4d30d94e7":
        return "核对姓名、日期、岗位和特殊备注是否来自同一行。"
    return "核对引用窗口是否覆盖事实中的完整要求，而不只是关键词。"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="outputs/research/demo2-citation-audit-20261117-v3.json",
    )
    parser.add_argument(
        "--output",
        default="outputs/research/demo2-citation-review-queue-20261117.json",
    )
    args = parser.parse_args()
    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = ROOT / input_path
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = ROOT / output_path
    audit = json.loads(input_path.read_text(encoding="utf-8"))
    selected = [
        record for record in audit["records"]
        if record["anchor_strength"] in {"weak", "unresolved"}
    ]
    queue: list[dict[str, Any]] = []
    for index, record in enumerate(selected, start=1):
        queue.append({
            "review_id": f"CIT-{index:03d}",
            "priority": priority(record),
            "review_status": "needs_human",
            "family_id": record["family_id"],
            "repeat": record["repeat"],
            "route": record["route"],
            "item_id": record["item_id"],
            "source_ref": record["source_ref"],
            "anchor_strength": record["anchor_strength"],
            "source_quote": record["source_quote"],
            "facts": [detail["fact"] for detail in record["fact_details"]],
            "evidence_fact_coverage": record["evidence_fact_coverage"],
            "recommended_check": action(record),
        })
    summary = {
        "records_to_review": len(queue),
        "priority_counts": dict(Counter(item["priority"] for item in queue)),
        "family_counts": dict(Counter(item["family_id"] for item in queue)),
        "route_counts": dict(Counter(item["route"] for item in queue)),
        "review_status": "needs_human",
    }
    output = {
        "experiment": "demo2-citation-review-queue",
        "input": str(input_path.relative_to(ROOT)),
        "manifest_id": audit["manifest_id"],
        "summary": summary,
        "records": queue,
        "interpretation": "This is a human review queue, not an automatic semantic correctness verdict.",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"experiment": output["experiment"], "summary": summary}, ensure_ascii=False, indent=2))
    print(str(output_path))


if __name__ == "__main__":
    main()

