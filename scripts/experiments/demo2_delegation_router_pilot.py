"""Small provider-backed pilot for the Demo2 delegation router.

This is a routing-feature pilot, not a quality benchmark. It asks the configured
provider to extract structural facts from fixed Demo2 cases, then applies the
same deterministic score locally. Raw provider text is never written.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
from pathlib import Path
from typing import Any

import httpx


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "research" / "demo2-delegation-router-pilot-20261116.json"


CASES: list[dict[str, Any]] = [
    {
        "id": "one_todo",
        "task": "从一份岗位 JD 摘录学历和沟通要求，附原句，不评价候选人。",
        "ground_truth": "single_controller",
    },
    {
        "id": "three_cross_source_readonly",
        "task": "分别读取 JD、往来账表、入职时间表，提取各自字段并附原文；三项互不依赖，只读。",
        "ground_truth": "adaptive_readonly_workers",
    },
    {
        "id": "same_source_columns",
        "task": "从同一张往来明细表分别读取期初、本期借方、本期贷方、期末和方向，统一口径后汇总。",
        "ground_truth": "fixed_workflow",
    },
    {
        "id": "dependent_extract_then_check",
        "task": "先从规则文件提取口径，再按该口径核对账表记录；后一步依赖前一步。",
        "ground_truth": "single_controller",
    },
    {
        "id": "human_gate",
        "task": "整理候选人材料并决定是否录用；需要人工确认，不能代替招聘决定。",
        "ground_truth": "fixed_workflow",
    },
    {
        "id": "six_five_plus_summary",
        "task": "五条跨部门只读核对互不依赖，完成后再由一个汇总项形成统一简报。",
        "ground_truth": "adaptive_readonly_workers",
    },
    {
        "id": "missing_source",
        "task": "整理财务核对、岗位要求和入职安排，但其中财务来源文件尚未提供。",
        "ground_truth": "fixed_workflow",
    },
]


SYSTEM = """你是 Demo2 的路由事实提取器，不负责执行任务。
只从任务描述提取结构事实，不把待办数量直接等同于 Agent 数量。
输出一个 JSON 对象，字段必须完整：
independent_root_count (整数), dependency_coupling (0到1), source_disjointness (0到1),
work_granularity (0到1), verification_separability (0到1), context_interference (0到1),
human_gate (布尔), side_effect (布尔), source_missing (布尔),
model_route (single_controller|fixed_workflow|adaptive_readonly_workers),
benefit_candidates (字符串数组)。
如果不确定，使用更保守的高风险值，并把原因写入 benefit_candidates。
不要输出 Markdown，不要输出额外字段。"""


def _load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for path in (ROOT / ".env", ROOT / ".env.example"):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.lstrip().startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values.setdefault(key.strip(), value.strip())
    for key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_TIMEOUT_SECONDS"):
        if os.getenv(key):
            values[key] = os.environ[key]
    return values


def _score(facts: dict[str, Any]) -> dict[str, Any]:
    roots = max(0, int(facts.get("independent_root_count", 0)))
    coupling = min(1.0, max(0.0, float(facts.get("dependency_coupling", 1.0))))
    disjoint = min(1.0, max(0.0, float(facts.get("source_disjointness", 0.0))))
    work = min(1.0, max(0.0, float(facts.get("work_granularity", 0.0))))
    verify = min(1.0, max(0.0, float(facts.get("verification_separability", 0.0))))
    interference = min(1.0, max(0.0, float(facts.get("context_interference", 0.0))))
    blocked = bool(facts.get("human_gate")) or bool(facts.get("side_effect")) or bool(facts.get("source_missing"))

    parallel_gain = min(1.0, max(0.0, (roots - 1) / 4.0)) * (1.0 - coupling) * work
    isolation_gain = disjoint * interference
    review_gain = verify * (1.0 - coupling)
    coordination_cost = min(1.0, 0.20 + 0.16 * max(0, roots - 1) + 0.35 * coupling)
    cognitive_cost = min(1.0, 0.12 + 0.10 * max(0, roots - 1))
    failure_cost = min(1.0, 0.45 * coupling + 0.25 * (1.0 - disjoint))
    benefit = 0.45 * parallel_gain + 0.35 * isolation_gain + 0.20 * review_gain
    cost = 0.40 * coordination_cost + 0.25 * cognitive_cost + 0.35 * failure_cost
    net_score = benefit - cost

    if roots < 2:
        route = "single_controller"
    elif blocked:
        route = "fixed_workflow"
    elif net_score >= 0.10 and disjoint >= 0.55 and coupling <= 0.45:
        route = "adaptive_readonly_workers"
    elif coupling >= 0.55 or disjoint < 0.45:
        route = "fixed_workflow"
    else:
        route = "single_controller"
    return {
        "route": route,
        "parallel_gain": round(parallel_gain, 4),
        "isolation_gain": round(isolation_gain, 4),
        "review_gain": round(review_gain, 4),
        "coordination_cost": round(coordination_cost, 4),
        "cognitive_cost": round(cognitive_cost, 4),
        "failure_cost": round(failure_cost, 4),
        "benefit": round(benefit, 4),
        "cost": round(cost, 4),
        "net_score": round(net_score, 4),
        "blocked": blocked,
    }


def _parse(content: str) -> dict[str, Any]:
    value = content.strip()
    if value.startswith("```"):
        value = value.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("provider returned a non-object")
    return parsed


def main() -> int:
    config = _load_env()
    base_url = config.get("LLM_BASE_URL", "").rstrip("/")
    api_key = config.get("LLM_API_KEY", "")
    model = config.get("LLM_MODEL", "deepseek-v4-pro")
    if not base_url or not api_key or api_key in {"replace_me", "test-only"}:
        print("LLM configuration is missing or placeholder", file=sys.stderr)
        return 2

    headers = {"Authorization": f"Bearer {api_key}"}
    all_runs: list[dict[str, Any]] = []
    timeout = float(config.get("LLM_TIMEOUT_SECONDS", "60"))
    # The configured endpoint is reachable directly; inherited proxy settings
    # terminate its TLS renegotiation before the provider can respond.
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        for repeat in range(2):
            for case in CASES:
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": SYSTEM},
                        {"role": "user", "content": json.dumps({"case_id": case["id"], "task": case["task"]}, ensure_ascii=False)},
                    ],
                    "temperature": 0,
                    "max_tokens": 600,
                    "response_format": {"type": "json_object"},
                    "thinking": {"type": "disabled"},
                }
                try:
                    response = client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
                    if response.status_code == 400 and "response_format" in response.text.lower():
                        payload.pop("response_format", None)
                        response = client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
                    response.raise_for_status()
                    content = response.json()["choices"][0]["message"]["content"]
                    facts = _parse(content)
                    score = _score(facts)
                    all_runs.append({
                        "repeat": repeat + 1,
                        "case_id": case["id"],
                        "ground_truth": case["ground_truth"],
                        "model_route": facts.get("model_route"),
                        "facts": {
                            key: facts.get(key)
                            for key in (
                                "independent_root_count", "dependency_coupling", "source_disjointness",
                                "work_granularity", "verification_separability", "context_interference",
                                "human_gate", "side_effect", "source_missing", "benefit_candidates",
                            )
                        },
                        "score": score,
                    })
                except Exception as exc:  # pilot records failure without raw provider output
                    detail = str(exc)[:120]
                    if "response" in detail.lower() or "content" in detail.lower():
                        detail = "provider_response_shape"
                    all_runs.append({"repeat": repeat + 1, "case_id": case["id"], "error": type(exc).__name__, "detail": detail})

    scored = [item for item in all_runs if "score" in item]
    summary: dict[str, Any] = {
        "experiment": "demo2-delegation-router-pilot",
        "date": "2026-11-16",
        "model": model,
        "repeats": 2,
        "cases": len(CASES),
        "raw_provider_text_saved": False,
        "runs": all_runs,
    }
    if scored:
        summary["deterministic_route_accuracy"] = round(
            sum(item["score"]["route"] == item["ground_truth"] for item in scored) / len(scored), 4
        )
        summary["model_route_accuracy"] = round(
            sum(item["model_route"] == item["ground_truth"] for item in scored) / len(scored), 4
        )
        summary["net_score_by_case"] = {
            case_id: round(statistics.mean(item["score"]["net_score"] for item in scored if item["case_id"] == case_id), 4)
            for case_id in {item["case_id"] for item in scored}
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: summary.get(key) for key in ("experiment", "model", "repeats", "cases", "deterministic_route_accuracy", "model_route_accuracy", "net_score_by_case")}, ensure_ascii=False, indent=2))
    print(str(OUT))
    return 0 if scored else 1


if __name__ == "__main__":
    raise SystemExit(main())
