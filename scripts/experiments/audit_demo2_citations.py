"""Audit server-owned Demo2 citation records without saving Provider raw text."""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

from scripts.experiments.run_demo2_manifest_pilot import _fact_tokens, normalize_quote, source_contexts


ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "outputs" / "research"


def fact_support(fact: str, source: str) -> dict[str, Any]:
    fact_text = fact.strip()
    normalized_source = normalize_quote(source)
    normalized_fact = normalize_quote(fact_text)
    exact = bool(fact_text and fact_text in source)
    normalized = bool(normalized_fact and normalized_fact in normalized_source)
    tokens = _fact_tokens(fact_text)
    token_hits = [token for token in tokens if token in source]
    return {
        "fact": fact_text,
        "exact_in_source": exact,
        "normalized_in_source": normalized,
        "token_count": len(tokens),
        "token_hits": token_hits,
        "lexical_overlap": bool(token_hits),
        "supported": exact or normalized,
    }


def audit_record(record: dict[str, Any], contexts: dict[str, str], metadata: dict[str, Any]) -> dict[str, Any]:
    source_ref = record["source_ref"]
    source = contexts.get(source_ref, "")
    quote = record.get("source_quote", "")
    fact_rows = [fact_support(fact, source) for fact in record.get("facts", [])]
    evidence_fact_rows = [fact_support(fact, quote) for fact in record.get("facts", [])]
    quote_supports_fact = any(quote and quote in fact["fact"] for fact in fact_rows)
    exact_facts = sum(1 for fact in fact_rows if fact["exact_in_source"] or fact["normalized_in_source"])
    supported_facts = sum(1 for fact in fact_rows if fact["supported"])
    evidence_supported_facts = sum(1 for fact in evidence_fact_rows if fact["supported"])
    fact_coverage = round(supported_facts / len(fact_rows), 4) if fact_rows else 0.0
    evidence_coverage = round(evidence_supported_facts / len(evidence_fact_rows), 4) if evidence_fact_rows else 0.0
    if record.get("mode") == "unresolved":
        anchor_strength = "unresolved"
    elif record.get("mode") == "exact_fact" and evidence_coverage >= 0.75:
        anchor_strength = "strong"
    elif evidence_coverage >= 0.5 and len(quote) >= 20:
        anchor_strength = "medium"
    else:
        anchor_strength = "weak"
    return {
        **metadata,
        "item_id": record.get("item_id", ""),
        "source_ref": source_ref,
        "mode": record.get("mode", ""),
        "source_quote": quote,
        "quote_in_source": bool(quote and quote in source),
        "quote_supports_fact": quote_supports_fact,
        "facts_total": len(fact_rows),
        "facts_exact_or_normalized": exact_facts,
        "facts_supported": supported_facts,
        "fact_coverage": fact_coverage,
        "evidence_facts_supported": evidence_supported_facts,
        "evidence_fact_coverage": evidence_coverage,
        "anchor_strength": anchor_strength,
        "fact_details": fact_rows,
    }


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    modes = Counter(record["mode"] for record in records)
    token_rows = [record for record in records if record["mode"] in {"token_window", "context_window"}]
    unresolved_rows = [record for record in records if record["mode"] == "unresolved"]
    strong_or_medium_token_rows = [record for record in token_rows if record["anchor_strength"] in {"strong", "medium"}]
    weak_anchor_rows = [record for record in records if record["anchor_strength"] == "weak"]
    return {
        "records": len(records),
        "modes": dict(modes),
        "token_window_records": len(token_rows),
        "token_window_quote_in_source_rate": round(
            sum(record["quote_in_source"] for record in token_rows) / len(token_rows), 4
        ) if token_rows else None,
        "context_window_evidence_fact_coverage_mean": round(
            statistics.mean(record["evidence_fact_coverage"] for record in token_rows), 4
        ) if token_rows else None,
        "context_window_strong_or_medium_rate": round(
            len(strong_or_medium_token_rows) / len(token_rows), 4
        ) if token_rows else None,
        "weak_anchor_records": len(weak_anchor_rows),
        "unresolved_records": len(unresolved_rows),
        "unresolved_fact_supported_records": sum(
            record["facts_supported"] > 0 for record in unresolved_rows
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="outputs/research/demo2-manifest-paired-baseline-20261117-v2.json",
    )
    parser.add_argument(
        "--output",
        default="outputs/research/demo2-citation-audit-20261117.json",
    )
    args = parser.parse_args()
    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = ROOT / input_path
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = ROOT / output_path
    result = json.loads(input_path.read_text(encoding="utf-8"))
    contexts = source_contexts()
    records: list[dict[str, Any]] = []
    for row in result["rows"]:
        for route in row.get("routes", []):
            for citation in route.get("citation_records", []):
                records.append(audit_record(
                    citation,
                    contexts,
                    {
                        "family_id": row["family_id"],
                        "repeat": row["repeat"],
                        "route": route["route"],
                        "run_status": route["status"],
                    },
                ))
    audit = {
        "experiment": "demo2-citation-audit",
        "input": str(input_path.relative_to(ROOT)),
        "manifest_id": result["manifest_id"],
        "raw_provider_text_saved": False,
        "summary": summarize(records),
        "records": records,
        "interpretation": "Support means exact/normalized containment only, not entailment. Token overlap is diagnostic only. Semantic paraphrases require separate review; this is not evidence precision.",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"experiment": audit["experiment"], "summary": audit["summary"]}, ensure_ascii=False, indent=2))
    print(str(output_path))


if __name__ == "__main__":
    main()

