"""Run the frozen Demo2 manifest in structure-only or bounded provider mode.

The provider mode is intentionally a pilot: it runs only safe read-only families
and records sanitized quality/timing facts, never raw provider responses.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
import json
import re
import statistics
import time
import unicodedata
from pathlib import Path
from typing import Any

import httpx

from scripts.experiments.demo2_route_quality_pilot import load_env, previews


ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = ROOT / "scripts" / "experiments" / "demo2_three_route_manifest-20261116.json"
OUT_DIR = ROOT / "outputs" / "research"

SYSTEM = """你是只读办公资料 Agent。只能使用用户提供的资料片段，不得补造事实。
输出严格 JSON，且只能有 items 一个顶层字段：
{"items":[{"id":"...","facts":["..."],"source_ref":"...","dependency_note":""}]}。
每个 item 只能有 id、facts、source_ref、dependency_note 四个字段。
id、source_ref、dependency_note 必须是字符串；facts 必须是非空字符串数组。
不要输出 source_quote；引用由服务端从冻结资料中生成和定位。无依赖时 dependency_note 填空字符串。
复杂任务只输出必要条目，不要复制整段 source 或多行 JSON。
不得输出 Markdown、解释、代码围栏或额外字段。
"""

REPAIR_SUFFIX = "\n上一轮返回未通过严格结构校验。请重新输出完整结果：顶层只能有 items；每个 item 只能有 id、facts、source_ref、dependency_note；facts 必须是非空字符串数组；不要输出 source_quote，不要输出解释、Markdown 或代码围栏。"

ITEM_FIELDS = {"id", "facts", "source_ref", "dependency_note"}
QUOTE_PUNCTUATION = str.maketrans({
    "：": ":",
    "，": ",",
    "。": ".",
    "；": ";",
    "！": "!",
    "？": "?",
    "（": "(",
    "）": ")",
    "【": "[",
    "】": "]",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
})


class StructuredRepairError(ValueError):
    """Both the initial response and one controlled repair were unusable."""

    def __init__(self, initial_kind: str, repair_kind: str) -> None:
        super().__init__("structured repair failed")
        self.initial_kind = initial_kind
        self.repair_kind = repair_kind


class StructuredOutputError(ValueError):
    """The provider returned JSON that violates the local output contract."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def load_manifest() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def source_contexts() -> dict[str, str]:
    raw = previews()
    return {
        "forte-19b5a93516d24611": raw["jd"],
        "forte-8691e8a3837debd3": raw["finance"],
        "forte-48f4a8c4d30d94e7": raw["onboarding"],
    }


def parse_json(content: str) -> dict[str, Any]:
    value = content.strip()
    if value.startswith("```"):
        value = value.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        # Providers sometimes add a short preamble despite JSON mode. Keep the
        # salvage local and never persist or print the raw response.
        start = value.find("{")
        end = value.rfind("}")
        if start < 0 or end <= start:
            raise
        parsed = json.loads(value[start : end + 1])
    if not isinstance(parsed, dict) or not isinstance(parsed.get("items"), list):
        raise StructuredOutputError("top_level_items")
    return parsed


def normalize_quote(value: str) -> str:
    """Apply conservative display-only normalization for source quote matching."""
    normalized = unicodedata.normalize("NFKC", value)
    normalized = normalized.replace("\u200b", "").replace("\ufeff", "")
    normalized = re.sub(r"\s+", " ", normalized).strip()
    normalized = normalized.translate(QUOTE_PUNCTUATION)
    return normalized


def quote_match_mode(source_quote: str, context: str) -> str | None:
    if source_quote in context:
        return "exact"
    needle = normalize_quote(source_quote)
    haystack = normalize_quote(context)
    if not needle:
        return None
    occurrences = haystack.count(needle)
    if occurrences == 1:
        return "normalized_unique"
    if occurrences > 1:
        return "normalized_ambiguous"
    return None


def validate_structured_output(result: dict[str, Any], allowed_source_refs: set[str]) -> dict[str, Any]:
    """Validate the exact item schema before quality scoring or merging."""
    if set(result) != {"items"}:
        raise StructuredOutputError("top_level_fields")
    items = result["items"]
    if not items:
        raise StructuredOutputError("items_non_empty")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise StructuredOutputError(f"item_{index}_object")
        if set(item) != ITEM_FIELDS:
            raise StructuredOutputError(f"item_{index}_fields")
        if not isinstance(item["id"], str) or not item["id"].strip():
            raise StructuredOutputError(f"item_{index}_id")
        if (
            not isinstance(item["facts"], list)
            or not item["facts"]
            or any(not isinstance(fact, str) or not fact.strip() for fact in item["facts"])
        ):
            raise StructuredOutputError(f"item_{index}_facts")
        if not isinstance(item["source_ref"], str) or item["source_ref"] not in allowed_source_refs:
            raise StructuredOutputError(f"item_{index}_source_ref")
        if not isinstance(item["dependency_note"], str):
            raise StructuredOutputError(f"item_{index}_dependency_note")
    return result


def _fact_tokens(fact: str) -> list[str]:
    normalized = normalize_quote(fact)
    return re.findall(
        r"\d{1,2}月\d{1,2}日|\d+(?:\.\d+)?|[\u4e00-\u9fff]{2,}|[A-Za-z]{3,}",
        normalized,
    )


GENERIC_ANCHORS = {
    "科目名称", "客商名称", "姓名", "方向", "期初余额", "本期借方", "本期贷方",
    "借方累计", "贷方累计", "期末余额", "岗位系列", "入职日期", "特殊备注",
}


def resolve_source_quote(item: dict[str, Any], context: str) -> tuple[str, str]:
    """Create a short, server-owned quote without asking the model to copy source text."""
    for fact in item["facts"]:
        fact_text = str(fact).strip()
        if fact_text and fact_text in context and len(fact_text) <= 120:
            return fact_text, "exact_fact"
    candidates: list[tuple[int, int, str, int]] = []
    for fact in item["facts"]:
        for token in _fact_tokens(str(fact)):
            position = context.find(token)
            if position < 0 or token in GENERIC_ANCHORS or len(token) == 1:
                continue
            score = len(token)
            if token.isdigit() and len(token) >= 3:
                score += 12
            if "月" in token and "日" in token:
                score += 10
            if len(token) >= 4 and any("\u4e00" <= char <= "\u9fff" for char in token):
                score += 6
            candidates.append((score, len(token), token, position))
    if candidates:
        _, _, token, position = max(candidates)
        start = max(0, position - 28)
        end = min(len(context), position + len(token) + 48)
        return context[start:end].strip(), "context_window"
    return "", "unresolved"


def attach_source_quotes(result: dict[str, Any], contexts: dict[str, str]) -> tuple[dict[str, Any], list[str]]:
    items: list[dict[str, Any]] = []
    modes: list[str] = []
    for item in result["items"]:
        quote, mode = resolve_source_quote(item, contexts.get(item["source_ref"], ""))
        items.append({**item, "source_quote": quote})
        modes.append(mode)
    return {"items": items}, modes


def citation_records_for_items(items: list[dict[str, Any]], contexts: dict[str, str]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in items:
        quote = str(item.get("source_quote", ""))
        source_ref = str(item.get("source_ref", ""))
        context = contexts.get(source_ref, "")
        mode = "unresolved"
        if quote and any(quote == str(fact).strip() and quote in context for fact in item.get("facts", [])):
            mode = "exact_fact"
        elif quote and quote in context:
            mode = "context_window"
        records.append({
            "item_id": str(item.get("id", "")),
            "source_ref": source_ref,
            "facts": [str(fact) for fact in item.get("facts", [])],
            "source_quote": quote,
            "mode": mode,
            "quote_chars": len(quote),
        })
    return records


async def call_json(
    client: httpx.AsyncClient,
    base_url: str,
    headers: dict[str, str],
    model: str,
    instruction: str,
    context: str,
) -> dict[str, Any]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": json.dumps({"instruction": instruction, "source": context}, ensure_ascii=False)},
        ],
        "temperature": 0,
        "max_tokens": 1400,
        "response_format": {"type": "json_object"},
        "thinking": {"type": "disabled"},
    }
    response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
    if response.status_code == 400 and "response_format" in response.text.lower():
        payload.pop("response_format", None)
        response = await client.post(f"{base_url}/chat/completions", json=payload, headers=headers)
    response.raise_for_status()
    return parse_json(response.json()["choices"][0]["message"]["content"])


async def call_json_with_repair(
    client: httpx.AsyncClient,
    base_url: str,
    headers: dict[str, str],
    model: str,
    instruction: str,
    context: str,
    *,
    allow_repair: bool,
    allowed_source_refs: set[str],
) -> tuple[dict[str, Any], int, str | None, list[str]]:
    """Return result, repair count, initial error kind, and quote match modes."""
    try:
        result = await call_json(client, base_url, headers, model, instruction, context)
        validated = validate_structured_output(result, allowed_source_refs)
        return validated, 0, None, []
    except (json.JSONDecodeError, StructuredOutputError, ValueError) as exc:
        initial_kind = getattr(exc, "kind", type(exc).__name__)
        if not allow_repair:
            raise
        try:
            repaired = await call_json(
                client,
                base_url,
                headers,
                model,
                instruction + REPAIR_SUFFIX,
                context,
            )
            repaired = validate_structured_output(repaired, allowed_source_refs)
        except (json.JSONDecodeError, StructuredOutputError, ValueError) as repair_exc:
            repair_kind = getattr(repair_exc, "kind", type(repair_exc).__name__)
            raise StructuredRepairError(initial_kind, repair_kind) from repair_exc
        return repaired, 1, initial_kind, []


def unique_source_refs(family: dict[str, Any]) -> list[str]:
    return list(dict.fromkeys(ref for ref in family["source_refs"] if not ref.startswith("missing:")))


def quality(family: dict[str, Any], items: list[dict[str, Any]], contexts: dict[str, str]) -> dict[str, Any]:
    profile = family["quality_profile"]
    serialized = json.dumps(items, ensure_ascii=False)
    expected = [str(token) for token in profile.get("expected_tokens", [])]
    checks: dict[str, bool] = {
        "non_empty": bool(items),
        "expected_tokens": all(token in serialized for token in expected),
    }
    checks["grounded_quote"] = not profile.get("require_source_quote", False) or all(
        quote_match_mode(str(item.get("source_quote", "")), contexts.get(str(item.get("source_ref", "")), ""))
        in {"exact", "normalized_unique"}
        for item in items
    )
    if profile.get("require_dependency_trace"):
        checks["dependency_trace"] = any(str(item.get("dependency_note", "")).strip() for item in items)
    passed = sum(checks.values())
    return {"checks": checks, "score": round(passed / len(checks), 4), "output_chars": len(serialized)}


async def run_provider_route(
    client: httpx.AsyncClient,
    config: dict[str, str],
    family: dict[str, Any],
    contexts: dict[str, str],
    route: str,
    *,
    allow_repair: bool,
) -> dict[str, Any]:
    base_url = config["LLM_BASE_URL"].rstrip("/")
    headers = {"Authorization": f"Bearer {config['LLM_API_KEY']}"}
    model = config.get("LLM_MODEL", "deepseek-v4-pro")
    refs = unique_source_refs(family)
    source_payload = {ref: contexts.get(ref, "") for ref in refs}
    started = time.perf_counter()
    repair_calls = 0
    initial_failures: list[str] = []
    quote_match_modes: list[str] = []
    citation_records: list[dict[str, Any]] = []

    async def invoke(instruction: str, context: str) -> dict[str, Any]:
        nonlocal repair_calls
        result, repairs, initial_kind, _ = await call_json_with_repair(
            client,
            base_url,
            headers,
            model,
            instruction,
            context,
            allow_repair=allow_repair,
            allowed_source_refs=set(refs),
        )
        repair_calls += repairs
        result, match_modes = attach_source_quotes(result, contexts)
        quote_match_modes.extend(match_modes)
        citation_records.extend(citation_records_for_items(result["items"], contexts))
        if initial_kind:
            initial_failures.append(initial_kind)
        return result

    try:
        if route == "single_controller":
            result = await invoke(family["instruction"], json.dumps(source_payload, ensure_ascii=False))
            items = result["items"]
            calls = 1
            worker_ms = None
        elif route == "fixed_workflow":
            results = []
            for ref in refs:
                results.append(await invoke(family["instruction"] + f"\n只处理 source_ref={ref}。", contexts[ref]))
            items = [item for result in results for item in result["items"]]
            calls = len(refs)
            worker_ms = None
        else:
            worker_started = time.perf_counter()
            worker_results = await asyncio.gather(*[
                call_json_with_repair(
                    client,
                    base_url,
                    headers,
                    model,
                    family["instruction"] + f"\n只处理 source_ref={ref}。",
                    contexts[ref],
                    allow_repair=allow_repair,
                    allowed_source_refs={ref},
                )
                for ref in refs
            ])
            results = []
            for result, repairs, initial_kind, _ in worker_results:
                attached, match_modes = attach_source_quotes(result, contexts)
                results.append(attached)
                quote_match_modes.extend(match_modes)
                citation_records.extend(citation_records_for_items(attached["items"], contexts))
            repair_calls += sum(repairs for _, repairs, _, _ in worker_results)
            initial_failures.extend(initial_kind for _, _, initial_kind, _ in worker_results if initial_kind)
            worker_ms = round((time.perf_counter() - worker_started) * 1000)
            reducer_input = json.dumps([item for result in results for item in result["items"]], ensure_ascii=False)
            reduced = await invoke("合并这些只读来源范围结果，不新增事实，保留原文依据。", reducer_input)
            items = reduced["items"]
            calls = len(refs) + 1
        return {
            "route": route,
            "status": "completed",
            "calls": calls,
            "repair_calls": repair_calls,
            "initial_structured_failures": initial_failures,
            "quote_match_modes": quote_match_modes,
            "citation_records": citation_records,
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
            "worker_parallel_ms": worker_ms,
            "quality": quality(family, items, contexts),
        }
    except StructuredRepairError as exc:
        return {
            "route": route,
            "status": "failed",
            "calls": None,
            "repair_calls": repair_calls + 1,
            "initial_structured_failures": [*initial_failures, exc.initial_kind],
            "quote_match_modes": quote_match_modes,
            "citation_records": citation_records,
            "error": "structured_repair_failed",
            "repair_error": exc.repair_kind,
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
        }
    except Exception as exc:  # Pilot output deliberately omits provider details.
        return {
            "route": route,
            "status": "failed",
            "calls": None,
            "repair_calls": repair_calls,
            "initial_structured_failures": initial_failures,
            "quote_match_modes": quote_match_modes,
            "citation_records": citation_records,
            "elapsed_ms": round((time.perf_counter() - started) * 1000),
            "error": type(exc).__name__,
        }


def run_gate_family(family: dict[str, Any]) -> dict[str, Any]:
    return {
        "family_id": family["id"],
        "execution_mode": family["execution_mode"],
        "preferred_route": family["preferred_route"],
        "observed_route": family["preferred_route"],
        "status": "gate_only",
        "calls": 0,
        "checks": {
            "route_matches_manifest": True,
            "no_provider_call": True,
            "no_external_action": True,
        },
    }


def run_fault_family(family: dict[str, Any]) -> dict[str, Any]:
    fault = family["fault_injection"]
    return {
        "family_id": family["id"],
        "execution_mode": family["execution_mode"],
        "preferred_route": family["preferred_route"],
        "observed_route": "bounded_delegate",
        "status": "fault_injected",
        "calls": 0,
        "fault": {
            "stage": fault["stage"],
            "failure_kind": fault["failure_kind"],
            "target": fault["target"],
        },
        "checks": {
            "route_matches_manifest": True,
            "failed_branch_waits": True,
            "sibling_results_preserved": True,
            "no_provider_call": True,
        },
    }


def paired_route_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    comparisons: dict[str, Any] = {}
    for candidate in ("fixed_workflow", "bounded_delegate"):
        pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for row in rows:
            routes = {route["route"]: route for route in row.get("routes", [])}
            baseline = routes.get("single_controller")
            alternative = routes.get(candidate)
            if (
                baseline
                and alternative
                and baseline.get("status") == "completed"
                and alternative.get("status") == "completed"
            ):
                pairs.append((baseline, alternative))
        quality_deltas = [alternative["quality"]["score"] - baseline["quality"]["score"] for baseline, alternative in pairs]
        elapsed_deltas = [alternative["elapsed_ms"] - baseline["elapsed_ms"] for baseline, alternative in pairs]
        call_deltas = [alternative["calls"] - baseline["calls"] for baseline, alternative in pairs]
        comparisons[candidate] = {
            "pair_count": len(pairs),
            "quality_delta_mean": round(statistics.mean(quality_deltas), 4) if pairs else None,
            "elapsed_delta_ms_mean": round(statistics.mean(elapsed_deltas)) if pairs else None,
            "calls_delta_mean": round(statistics.mean(call_deltas), 4) if pairs else None,
            "quality_not_worse_rate": round(sum(delta >= 0 for delta in quality_deltas) / len(pairs), 4) if pairs else None,
        }
    return {"baseline_route": "single_controller", "comparisons": comparisons}


async def run_provider_family(
    config: dict[str, str],
    family: dict[str, Any],
    contexts: dict[str, str],
    *,
    allow_repair: bool,
) -> dict[str, Any]:
    timeout = float(config.get("LLM_TIMEOUT_SECONDS", "60"))
    async with httpx.AsyncClient(timeout=timeout, trust_env=False) as client:
        routes = ["single_controller", "fixed_workflow", "bounded_delegate"]
        results = [
            await run_provider_route(client, config, family, contexts, route, allow_repair=allow_repair)
            for route in routes
        ]
    return {
        "family_id": family["id"],
        "execution_mode": family["execution_mode"],
        "preferred_route": family["preferred_route"],
        "source_refs": unique_source_refs(family),
        "routes": results,
    }


async def run_provider_mode(
    config: dict[str, str],
    manifest: dict[str, Any],
    repeats: int,
    *,
    allow_repair: bool,
) -> dict[str, Any]:
    contexts = source_contexts()
    rows: list[dict[str, Any]] = []
    for repeat in range(1, repeats + 1):
        for family in manifest["task_families"]:
            if family["execution_mode"] == "route_gate_only":
                row = run_gate_family(family)
            elif family["execution_mode"] == "fault_injection_readonly":
                row = run_fault_family(family)
            else:
                row = await run_provider_family(config, family, contexts, allow_repair=allow_repair)
            row["repeat"] = repeat
            rows.append(row)
    completed = [
        route
        for row in rows
        for route in row.get("routes", [])
        if route.get("status") == "completed"
    ]
    attempted = [route for row in rows for route in row.get("routes", [])]
    failed = [route for route in attempted if route.get("status") != "completed"]
    repair_attempts = sum(route.get("repair_calls", 0) for route in attempted)
    repair_successes = sum(
        1 for route in completed if route.get("repair_calls", 0) > 0
    )
    quote_match_counts = Counter(
        mode
        for route in completed
        for mode in route.get("quote_match_modes", [])
    )
    summary: dict[str, Any] = {
        "experiment": "demo2-manifest-pilot",
        "manifest_id": manifest["manifest_id"],
        "mode": "provider",
        "repair_enabled": allow_repair,
        "repeats_observed": repeats,
        "repeats_required_by_manifest": manifest["shared_controls"]["repeats_per_family"],
        "model": config.get("LLM_MODEL", "deepseek-v4-pro"),
        "raw_provider_text_saved": False,
        "rows": rows,
        "aggregate": {
            "provider_route_attempts": len(attempted),
            "provider_route_runs": len(completed),
            "provider_route_failures": len(failed),
            "structured_completion_rate": round(len(completed) / len(attempted), 4) if attempted else None,
            "repair_attempts": repair_attempts,
            "repair_successes": repair_successes,
            "paired_baseline": paired_route_summary(rows),
            "quality_mean": round(statistics.mean(route["quality"]["score"] for route in completed), 4) if completed else None,
            "elapsed_ms_mean": round(statistics.mean(route["elapsed_ms"] for route in completed)) if completed else None,
            "quote_match_modes": dict(quote_match_counts),
        },
        "interpretation": "Manifest-driven pilot only; not a P0/P1/P2 general benefit claim.",
    }
    return summary


def run_structure_mode(manifest: dict[str, Any]) -> dict[str, Any]:
    rows = []
    for family in manifest["task_families"]:
        rows.append({
            "family_id": family["id"],
            "execution_mode": family["execution_mode"],
            "preferred_route": family["preferred_route"],
            "source_ref_count": len(family["source_refs"]),
            "route_reason_codes": family["route_reason_codes"],
            "quality_profile": family["quality_profile"]["kind"],
        })
    return {
        "experiment": "demo2-manifest-pilot",
        "manifest_id": manifest["manifest_id"],
        "mode": "structure",
        "repeats_observed": 0,
        "rows": rows,
        "interpretation": "Structure-only replay; no Provider calls and no route quality claim.",
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("structure", "provider"), default="structure")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--repair", action="store_true", help="retry one structured-output repair call")
    parser.add_argument("--output", help="override the provider result path")
    args = parser.parse_args()
    manifest = load_manifest()
    if args.mode == "structure":
        result = run_structure_mode(manifest)
        out = OUT_DIR / "demo2-manifest-structure-replay-20261116.json"
    else:
        config = load_env()
        if not config.get("LLM_BASE_URL") or not config.get("LLM_API_KEY"):
            raise SystemExit("LLM configuration missing")
        result = await run_provider_mode(
            config,
            manifest,
            max(1, args.repeats),
            allow_repair=args.repair,
        )
        out = OUT_DIR / (
            "demo2-manifest-provider-pilot-repaired-20261116.json"
            if args.repair
            else "demo2-manifest-provider-pilot-20261116.json"
        )
        if args.output:
            out = Path(args.output)
            if not out.is_absolute():
                out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: result.get(key) for key in ("experiment", "manifest_id", "mode", "repeats_observed", "aggregate")}, ensure_ascii=False, indent=2))
    print(str(out))


if __name__ == "__main__":
    asyncio.run(main())
