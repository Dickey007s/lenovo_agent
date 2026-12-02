"""Provider-backed single-vs-bounded-multi pilot on the real Demo2 source previews.

The task is deliberately read-only and bounded to three exact source snippets.
Only deterministic quality checks, call counts and elapsed times are persisted;
raw provider responses are not written.
"""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import time
from pathlib import Path
from typing import Any

import httpx

from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs" / "research" / "demo2-route-quality-pilot-20261116.json"

TASKS = {
    "jd": {
        "instruction": "从《外卖商户BD岗位JD.docx》摘录学历和沟通要求，保留优秀者可放宽等原文条件，形成两项便于查阅的要点；不评价候选人。",
        "expected": ["大专及以上学历", "优秀者可放宽", "沟通表达能力", "谈判技巧"],
        "ref": "forte-19b5a93516d24611",
    },
    "finance": {
        "instruction": "从《2026往来明细.xlsx》摘录绵阳长城发展融资担保有限公司其他应收往来这一行的期初余额、本期借方、本期贷方、期末余额和方向；空白保留空白，不推断付款、核销、逾期或风险。",
        "expected": ["1500000", "200000", "1700000", "借"],
        "ref": "forte-8691e8a3837debd3",
    },
    "onboarding": {
        "instruction": "从《3月20日-4月20日入职时间表.csv》摘出吴嘉木的入职日期、岗位和特殊备注，附原文；只摘录已写明的信息，不执行人事操作。",
        "expected": ["吴嘉木", "4月07日", "研发", "不开通研发权限"],
        "ref": "forte-48f4a8c4d30d94e7",
    },
}


SYSTEM = """你是只读办公资料 Agent。只能使用用户提供的资料片段，不得补造事实。
输出严格 JSON：{"items":[{"id":"...","facts":["..."],"source_quote":"...","uncertainty":""}]}。
facts 必须是可核对的摘录，source_quote 必须来自资料片段；不要输出 Markdown、解释或额外字段。
"""


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    for key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_TIMEOUT_SECONDS"):
        if os.getenv(key):
            values[key] = os.environ[key]
    return values


def previews() -> dict[str, str]:
    catalog = BenchmarkWorkspaceCatalog()
    result: dict[str, str] = {}
    for task_id, task in TASKS.items():
        preview = catalog.public_file(task["ref"])
        if task_id == "finance":
            row = next(row for row in preview["rows"] if "其他应收款" in row["values"][0] and "绵阳长城" in row["values"][1])
            result[task_id] = json.dumps({"columns": preview["columns"], "row": row}, ensure_ascii=False)
        elif task_id == "onboarding":
            row = next(row for row in preview["rows"] if row["values"][0] == "吴嘉木")
            result[task_id] = json.dumps({"columns": preview["columns"], "row": row}, ensure_ascii=False)
        else:
            result[task_id] = preview["text"]
    return result


def parse(content: str) -> dict[str, Any]:
    value = content.strip()
    if value.startswith("```"):
        value = value.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    parsed = json.loads(value)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("items"), list):
        raise ValueError("invalid structured output")
    return parsed


def quality(items: list[dict[str, Any]], source_by_id: dict[str, str]) -> dict[str, Any]:
    serialized = json.dumps(items, ensure_ascii=False)
    by_id = {str(item.get("id")): item for item in items if isinstance(item, dict)}
    checks: dict[str, bool] = {}
    for task_id, task in TASKS.items():
        item = by_id.get(task_id, {})
        item_text = json.dumps(item, ensure_ascii=False)
        checks[f"{task_id}.present"] = task_id in by_id
        checks[f"{task_id}.facts"] = all(expected in item_text for expected in task["expected"])
        quote = str(item.get("source_quote", ""))
        checks[f"{task_id}.quote_grounded"] = bool(quote) and quote in source_by_id[task_id]
    passed = sum(checks.values())
    return {"checks": checks, "score": round(passed / len(checks), 4), "output_chars": len(serialized)}


async def call(client: httpx.AsyncClient, base_url: str, headers: dict[str, str], model: str, instruction: str, context: str) -> dict[str, Any]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps({"instruction": instruction, "source": context}, ensure_ascii=False)},
        ],
        "temperature": 0,
        "max_tokens": 900,
        "response_format": {"type": "json_object"},
        "thinking": {"type": "disabled"},
    }
    response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
    if response.status_code == 400 and "response_format" in response.text.lower():
        payload.pop("response_format", None)
        response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
    response.raise_for_status()
    return parse(response.json()["choices"][0]["message"]["content"])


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
            "请完成以下三项待办，分别输出 id=jd、finance、onboarding。\n" + "\n".join(f"{key}: {value['instruction']}" for key, value in TASKS.items()),
            json.dumps(source_by_id, ensure_ascii=False),
        )
        single_ms = round((time.perf_counter() - started) * 1000)

        worker_started = time.perf_counter()
        worker_results = await asyncio.gather(*[
            call(client, base_url, headers, model, task["instruction"] + f"\n只输出 id={task_id}。", source_by_id[task_id])
            for task_id, task in TASKS.items()
        ])
        worker_ms = round((time.perf_counter() - worker_started) * 1000)
        reducer_input = json.dumps([item for result in worker_results for item in result["items"]], ensure_ascii=False)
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
        "single": {"calls": 1, "elapsed_ms": single_ms, "quality": quality(single["items"], source_by_id)},
        "bounded_multi": {"calls": 4, "worker_elapsed_ms": worker_ms, "elapsed_ms": worker_ms + reducer_ms, "quality": quality(reduced["items"], source_by_id)},
    }


async def main() -> None:
    config = load_env()
    if not config.get("LLM_BASE_URL") or not config.get("LLM_API_KEY"):
        raise SystemExit("LLM configuration missing")
    source_by_id = previews()
    results = [await run_once(config, source_by_id, repeat) for repeat in (1, 2)]
    summary = {
        "experiment": "demo2-route-quality-pilot",
        "date": "2026-11-16",
        "model": config.get("LLM_MODEL", "deepseek-v4-pro"),
        "repeats": len(results),
        "raw_provider_text_saved": False,
        "results": results,
        "aggregate": {
            "single_quality_mean": round(statistics.mean(item["single"]["quality"]["score"] for item in results), 4),
            "multi_quality_mean": round(statistics.mean(item["bounded_multi"]["quality"]["score"] for item in results), 4),
            "single_elapsed_ms_mean": round(statistics.mean(item["single"]["elapsed_ms"] for item in results)),
            "multi_elapsed_ms_mean": round(statistics.mean(item["bounded_multi"]["elapsed_ms"] for item in results)),
            "multi_worker_parallel_ms_mean": round(statistics.mean(item["bounded_multi"]["worker_elapsed_ms"] for item in results)),
        },
        "interpretation": "小样本只读输出质量试验；不证明通用业务质量或长期成本收益。",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary["aggregate"], ensure_ascii=False, indent=2))
    print(str(OUT))


if __name__ == "__main__":
    asyncio.run(main())
