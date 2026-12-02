"""Offline paired-route harness. This module does not call providers or Runtime."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("demo2_three_route_manifest-v2-20261119.json")
GOLD = Path(__file__).with_name("demo2_three_route_gold-v2-20261119.json")
OUTPUT = ROOT / "outputs/research/demo2-manifest-v2-offline-replay-20261119.json"
ROUTES = ("single_controller", "fixed_workflow", "bounded_delegate")
FAMILIES = {"disjoint_sources", "strong_dependency"}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def anchor(ref: str, source: dict, row: str, column: int) -> dict:
    return {
        "source_ref": ref, "row": int(row), "column": column,
        "field": source["columns"][column - 1], "value": source["rows"][row][column - 1],
    }


def rule_anchor(case: dict, sources: dict) -> dict:
    return anchor(case["rule"], sources[case["rule"]], "2", 1)


def ledger_anchors(case: dict, sources: dict) -> list[dict]:
    ledger = sources[case["ledger"]]
    return [anchor(case["ledger"], ledger, row, 1) for row in sorted(ledger["rows"], key=int)]


def claim(claim_id: str, value: int, anchors: list[dict]) -> dict:
    return {"claim_id": claim_id, "value": value, "anchors": anchors}


async def fixture_unit(unit: str, source_ref: str, source: dict, handoff: dict | None, dependent: bool) -> dict:
    if unit == "read_rule":
        evidence = anchor(source_ref, source, "2", 1)
        return claim("minimum_amount", evidence["value"], [evidence])

    entries = [anchor(source_ref, source, row, 1) for row in sorted(source["rows"], key=int)]
    if dependent:
        if not handoff or handoff["claim_id"] != "minimum_amount":
            raise ValueError("missing rule handoff")
        return claim("qualified_amount", sum(entry["value"] for entry in entries
                                             if entry["value"] >= handoff["value"]),
                     [*handoff["anchors"], *entries])
    return claim("total_amount", sum(entry["value"] for entry in entries), entries)


async def execute(case: dict, sources: dict, route: str) -> dict:
    if route not in ROUTES or case["family"] not in FAMILIES:
        raise ValueError("unknown route or family")
    dependent = case["family"] == "strong_dependency"
    receipts: list[dict] = []

    async def invoke(unit: str, wave: int, handoff: dict | None = None) -> dict:
        ref = case["rule" if unit == "read_rule" else "ledger"]
        result = await fixture_unit(unit, ref, sources[ref], handoff, dependent)
        receipts.append({
            "unit": unit, "wave": wave, "direct_source_refs": [ref],
            "handoff_digest": digest(handoff) if handoff is not None else None,
            "output_digest": digest(result),
        })
        return result

    if route == "bounded_delegate" and not dependent:
        policy, total = await asyncio.gather(invoke("read_rule", 1), invoke("read_ledger", 1))
    else:
        policy = await invoke("read_rule", 1)
        total = await invoke("read_ledger", 2, policy if dependent else None)

    return {
        "route": route, "claims": [policy, total], "stage_receipts": receipts,
        "planned_route_dispatches": 1 if route == "single_controller" else 2,
        "terminal_merge": "deterministic_shared",
        "provider_calls": 0, "provider_elapsed_ms": None, "provider_tokens": None,
    }


def score(case: dict, sources: dict, gold: dict, result: dict) -> dict:
    required = {"minimum_amount": [rule_anchor(case, sources)]}
    dependent = case["family"] == "strong_dependency"
    if dependent:
        required["qualified_amount"] = [*required["minimum_amount"], *ledger_anchors(case, sources)]
    else:
        required["total_amount"] = ledger_anchors(case, sources)
    if required.keys() != gold.keys():
        raise ValueError("invalid gold claim IDs")

    grouped: dict[str, list[dict]] = {key: [] for key in gold}
    unexpected = 0
    for item in result["claims"]:
        if item["claim_id"] not in grouped:
            unexpected += 1
        else:
            grouped[item["claim_id"]].append(item)
    checks = {}
    for key, matches in grouped.items():
        present_once = len(matches) == 1
        item = matches[0] if present_once else {}
        checks[key] = {
            "count": len(matches),
            "value_correct": type(item.get("value")) is int and item["value"] == gold[key],
            "anchors_complete": present_once and Counter(map(digest, item["anchors"]))
            == Counter(map(digest, required[key])),
        }

    trace = {r["unit"]: r for r in result["stage_receipts"]}
    read_rule, read_ledger = trace.get("read_rule", {}), trace.get("read_ledger", {})
    ledger_key = "qualified_amount" if dependent else "total_amount"
    trace_valid = (
        len(result["stage_receipts"]) == len(trace) == 2
        and read_rule.get("direct_source_refs") == [case["rule"]]
        and read_ledger.get("direct_source_refs") == [case["ledger"]]
        and read_rule.get("wave") == 1
        and read_rule.get("handoff_digest") is None
        and len(grouped["minimum_amount"]) == len(grouped[ledger_key]) == 1
        and read_rule.get("output_digest") == digest(grouped["minimum_amount"][0])
        and read_ledger.get("output_digest") == digest(grouped[ledger_key][0])
    )
    if dependent:
        trace_valid = (
            trace_valid and read_ledger.get("wave") == 2
            and read_rule["output_digest"] == read_ledger.get("handoff_digest")
        )
    else:
        expected_wave = 1 if result["route"] == "bounded_delegate" else 2
        trace_valid = trace_valid and read_ledger["wave"] == expected_wave and read_ledger["handoff_digest"] is None

    return {
        "claims": checks, "unexpected_claims": unexpected, "trace_valid": trace_valid,
        "pass": trace_valid and not unexpected
        and all(check["value_correct"] and check["anchors_complete"] for check in checks.values()),
    }


async def replay() -> dict:
    manifest = json.loads(MANIFEST.read_bytes())
    gold = json.loads(GOLD.read_bytes())
    cases, sources = manifest["cases"], manifest["sources"]
    assert manifest["manifest_id"] == gold["manifest_id"]
    assert tuple(manifest["routes"]) == ROUTES
    assert len(cases) == len(gold["cases"]) == len({case["id"] for case in cases})
    rows = []
    for case in cases:
        runs = [await execute(case, sources, route) for route in ROUTES]
        for run in runs:
            run["score"] = score(case, sources, gold["cases"][case["id"]], run)
        rows.append({"case_id": case["id"], "family": case["family"], "routes": runs})
    return {
        "manifest_id": manifest["manifest_id"],
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "candidate_gold_sha256": hashlib.sha256(GOLD.read_bytes()).hexdigest(),
        "label_status": gold["label_status"],
        "rows": rows,
        "attempts": sum(len(row["routes"]) for row in rows),
        "passed": sum(run["score"]["pass"] for row in rows for run in row["routes"]),
        "provider_calls": 0, "net_benefit": None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    result = asyncio.run(replay())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}, indent=2))
    if result["passed"] != result["attempts"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
