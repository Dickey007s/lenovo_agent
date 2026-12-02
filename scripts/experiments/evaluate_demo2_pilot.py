"""Evaluate the conservative vector-gated router on a saved Demo2 pilot."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "outputs" / "research" / "demo2-delegation-router-pilot-20261116.json"
OUTPUT = ROOT / "outputs" / "research" / "demo2-delegation-router-pilot-analysis-20261116.json"


def route_v2(facts: dict[str, object]) -> dict[str, object]:
    def number(name: str, default: float) -> float:
        value = facts.get(name)
        return default if value is None else float(value)

    roots = max(0, int(number("independent_root_count", 0)))
    coupling = min(1.0, max(0.0, number("dependency_coupling", 1.0)))
    disjoint = min(1.0, max(0.0, number("source_disjointness", 0.0)))
    work = min(1.0, max(0.0, number("work_granularity", 0.0)))
    verify = min(1.0, max(0.0, number("verification_separability", 0.0)))
    interference = min(1.0, max(0.0, number("context_interference", 0.0)))
    blocked = bool(facts.get("human_gate")) or bool(facts.get("side_effect")) or bool(facts.get("source_missing"))

    # V2 is deliberately not a single weighted score. It first enforces hard
    # gates, then requires one independently positive benefit mechanism.
    parallel_gain = min(1.0, max(0.0, (roots - 1) / 4.0)) * (1.0 - coupling) * max(work, 0.25)
    isolation_gain = disjoint * interference
    review_gain = verify * (1.0 - coupling)
    if roots < 2:
        route = "single_controller"
        reason = "独立根不足 2 条"
    elif blocked:
        route = "fixed_workflow"
        reason = "人工门、副作用或来源缺失"
    elif coupling >= 0.55 or disjoint < 0.45:
        route = "fixed_workflow"
        reason = "依赖耦合高或来源隔离不足"
    elif parallel_gain >= 0.12 or isolation_gain >= 0.45 or review_gain >= 0.65:
        route = "adaptive_readonly_workers"
        reason = "至少一个收益机制通过候选门"
    else:
        route = "single_controller"
        reason = "收益候选不足以覆盖协调开销"
    return {
        "route": route,
        "route_class": "multi" if route == "adaptive_readonly_workers" else "non_multi",
        "reason": reason,
        "parallel_gain": round(parallel_gain, 4),
        "isolation_gain": round(isolation_gain, 4),
        "review_gain": round(review_gain, 4),
    }


def main() -> None:
    data = json.loads(INPUT.read_text(encoding="utf-8"))
    rows = []
    for item in data.get("runs", []):
        if "facts" not in item:
            continue
        prediction = route_v2(item["facts"])
        rows.append({
            "repeat": item["repeat"],
            "case_id": item["case_id"],
            "ground_truth": item["ground_truth"],
            "ground_truth_class": "multi" if item["ground_truth"] == "adaptive_readonly_workers" else "non_multi",
            "model_route": item.get("model_route"),
            "prediction": prediction,
        })
    correct = sum(row["prediction"]["route_class"] == row["ground_truth_class"] for row in rows)
    multi_rows = [row for row in rows if row["prediction"]["route_class"] == "multi"]
    true_multi = [row for row in rows if row["ground_truth_class"] == "multi"]
    analysis = {
        "experiment": "demo2-delegation-router-pilot-analysis",
        "input": str(INPUT),
        "rows": rows,
        "class_accuracy": round(correct / len(rows), 4) if rows else None,
        "multi_precision": round(sum(row["ground_truth_class"] == "multi" for row in multi_rows) / len(multi_rows), 4) if multi_rows else None,
        "multi_recall": round(sum(row["prediction"]["route_class"] == "multi" for row in true_multi) / len(true_multi), 4) if true_multi else None,
        "interpretation": "只验证路由候选与硬门的一致性，不证明真实质量、时延或成本收益。",
    }
    OUTPUT.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: analysis[key] for key in ("class_accuracy", "multi_precision", "multi_recall", "interpretation")}, ensure_ascii=False, indent=2))
    print(str(OUTPUT))


if __name__ == "__main__":
    main()
