"""Compare single, fixed sequential, and bounded parallel Demo2 routes.

The experiment reuses the three real Demo2 source previews from the earlier
pilot. It records only deterministic checks, call counts, and timing; provider
responses are never persisted.
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.experiments.demo2_route_quality_pilot import (  # noqa: E402
    TASKS,
    call,
    load_env,
    previews,
    quality,
)


OUT = ROOT / "outputs" / "research" / "demo2-three-route-pilot-20261116.json"


async def run_once(config: dict[str, str], source_by_id: dict[str, str], repeat: int) -> dict[str, Any]:
    base_url = config["LLM_BASE_URL"].rstrip("/")
    headers = {"Authorization": f"Bearer {config['LLM_API_KEY']}"}
    model = config.get("LLM_MODEL", "deepseek-v4-pro")
    timeout = float(config.get("LLM_TIMEOUT_SECONDS", "60"))

    async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
        started = time.perf_counter()
        single = await call(
            client,
            base_url,
            headers,
            model,
            "请完成以下三项待办，分别输出 id=jd、finance、onboarding。\n"
            + "\n".join(f"{key}: {value['instruction']}" for key, value in TASKS.items()),
            json.dumps(source_by_id, ensure_ascii=False),
        )
        single_ms = round((time.perf_counter() - started) * 1000)

        fixed_started = time.perf_counter()
        fixed_results = []
        for task_id, task in TASKS.items():
            fixed_results.append(
                await call(
                    client,
                    base_url,
                    headers,
                    model,
                    task["instruction"] + f"\n只输出 id={task_id}。",
                    source_by_id[task_id],
                )
            )
        fixed_ms = round((time.perf_counter() - fixed_started) * 1000)
        fixed_items = [item for result in fixed_results for item in result["items"]]

        worker_started = time.perf_counter()
        worker_results = await asyncio.gather(
            *[
                call(
                    client,
                    base_url,
                    headers,
                    model,
                    task["instruction"] + f"\n只输出 id={task_id}。",
                    source_by_id[task_id],
                )
                for task_id, task in TASKS.items()
            ]
        )
        worker_ms = round((time.perf_counter() - worker_started) * 1000)
        reducer_input = json.dumps(
            [item for result in worker_results for item in result["items"]],
            ensure_ascii=False,
        )
        reducer_started = time.perf_counter()
        reduced = await call(
            client,
            base_url,
            headers,
            model,
            "合并三个只读 Worker 的结构化结果，保留各自 id 和原文依据，不新增事实。",
            reducer_input,
        )
        reducer_ms = round((time.perf_counter() - reducer_started) * 1000)

    return {
        "repeat": repeat,
        "single_controller": {
            "calls": 1,
            "elapsed_ms": single_ms,
            "quality": quality(single["items"], source_by_id),
        },
        "fixed_workflow": {
            "calls": len(TASKS),
            "elapsed_ms": fixed_ms,
            "quality": quality(fixed_items, source_by_id),
        },
        "bounded_multi": {
            "calls": len(TASKS) + 1,
            "worker_parallel_ms": worker_ms,
            "elapsed_ms": worker_ms + reducer_ms,
            "quality": quality(reduced["items"], source_by_id),
        },
    }


async def main() -> None:
    config = load_env()
    if not config.get("LLM_BASE_URL") or not config.get("LLM_API_KEY"):
        raise SystemExit("LLM configuration missing")

    source_by_id = previews()
    results = [await run_once(config, source_by_id, repeat) for repeat in (1, 2, 3)]
    aggregate = {
        "single_quality_mean": round(statistics.mean(item["single_controller"]["quality"]["score"] for item in results), 4),
        "fixed_quality_mean": round(statistics.mean(item["fixed_workflow"]["quality"]["score"] for item in results), 4),
        "multi_quality_mean": round(statistics.mean(item["bounded_multi"]["quality"]["score"] for item in results), 4),
        "single_elapsed_ms_mean": round(statistics.mean(item["single_controller"]["elapsed_ms"] for item in results)),
        "fixed_elapsed_ms_mean": round(statistics.mean(item["fixed_workflow"]["elapsed_ms"] for item in results)),
        "multi_elapsed_ms_mean": round(statistics.mean(item["bounded_multi"]["elapsed_ms"] for item in results)),
        "multi_worker_parallel_ms_mean": round(statistics.mean(item["bounded_multi"]["worker_parallel_ms"] for item in results)),
    }
    summary = {
        "experiment": "demo2-three-route-pilot",
        "date": "2026-11-16",
        "model": config.get("LLM_MODEL", "deepseek-v4-pro"),
        "repeats": len(results),
        "source_tasks": list(TASKS),
        "raw_provider_text_saved": False,
        "route_definitions": {
            "single_controller": "one call over all three source previews",
            "fixed_workflow": "three sequential source-scoped calls, deterministic merge",
            "bounded_multi": "three parallel source-scoped calls plus one reducer call",
        },
        "results": results,
        "aggregate": aggregate,
        "interpretation": "三条路线小样本只读对照；不证明通用业务质量、用户收益或长期成本收益。",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(aggregate, ensure_ascii=False, indent=2))
    print(str(OUT))


if __name__ == "__main__":
    asyncio.run(main())
