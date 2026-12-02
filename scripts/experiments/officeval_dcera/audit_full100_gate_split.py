"""Audit and export reproducible Full-100 69%-vs-31% Zero-Param Gate split proof."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
FULL100_SUMMARY = REPO / "outputs" / "officeval-full100-summary-20261127.json"
OUT_PATH = REPO / "outputs" / "officeval-full100-gate-split-audit-20261129.json"

PANEL_DIRS = {
    "FIX20": REPO / "outputs" / "officeval-cmav-v2-fix20-20261126",
    "HOLDOUT20": REPO / "outputs" / "officeval-cmav-v21-holdout20-20261126",
    "REMAIN60": REPO / "outputs" / "officeval-cmav-v21-remain60-20261127",
}


def _find_wa_grade(panel_dir: Path, tid: str) -> Path | None:
    for rel in (Path("cmav") / tid / "worker_A" / "grade.json", Path("worker_A") / tid / "grade.json"):
        p = panel_dir / rel
        if p.is_file():
            return p
    return None


def main() -> None:
    full = json.loads(FULL100_SUMMARY.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = full["per_task"]
    if len(rows) != 100:
        raise RuntimeError(f"Expected 100 tasks, got {len(rows)}")

    stay_rows: list[dict[str, Any]] = []
    trig_rows: list[dict[str, Any]] = []
    models_observed: set[str] = set()

    for r in rows:
        tid = r["task"]
        panel = r["panel"]
        pdir = PANEL_DIRS[panel]
        c_res_path = pdir / "cmav" / tid / "result.json"
        c_grd_path = pdir / "cmav" / tid / "grade.json"
        s_res_path = pdir / "single" / tid / "result.json"
        wa_grd_path = _find_wa_grade(pdir, tid)

        c_res = json.loads(c_res_path.read_text(encoding="utf-8"))
        for rec in c_res.get("receipts") or []:
            if rec.get("model"):
                models_observed.add(str(rec["model"]))
        if c_res.get("model"):
            models_observed.add(str(c_res["model"]))

        pdr = c_res["routing"]["post_draft_risk_a"]
        comp = pdr["components"]
        f01 = float(comp.get("invalid_or_empty", 0.0)) > 0.0
        f02 = float(comp.get("preservation_alarm", 0.0)) > 0.0
        f03 = float(comp.get("horizon_exhausted", 0.0)) > 0.0

        entry = {
            "task": tid,
            "panel": panel,
            "domain": r["domain"],
            "file_type": r["file_type"],
            "labor_h": r["labor_h"],
            "f01_invalid": f01,
            "f02_alarm": f02,
            "f03_exhausted": f03,
            "alarms": pdr.get("alarms") or [],
            "single_score": r["single"],
            "wa_score": r["wa"],
            "wb_score": r["wb"],
            "cmav_score": r["cmav"],
            "delta_cmav_vs_wa": round(float(r["cmav"]) - float(r["wa"]), 2),
            "delta_cmav_vs_single": round(float(r["cmav"]) - float(r["single"]), 2),
            "wa_tokens": r["wa_tok"],
            "cmav_tokens": r["c_tok"],
            "single_tokens": r["s_tok"],
            "sources": {
                "cmav_result": str(c_res_path.relative_to(REPO)),
                "cmav_grade": str(c_grd_path.relative_to(REPO)),
                "single_result": str(s_res_path.relative_to(REPO)),
                "wa_grade": str(wa_grd_path.relative_to(REPO)) if wa_grd_path else None,
            },
        }
        if f01 or f02:
            trig_rows.append(entry)
        else:
            stay_rows.append(entry)

    def _summarize(group: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(group)
        wa_tok = sum(x["wa_tokens"] for x in group)
        cmav_tok = sum(x["cmav_tokens"] for x in group)
        wa_mean = sum(x["wa_score"] for x in group) / n
        cmav_mean = sum(x["cmav_score"] for x in group) / n
        s_mean = sum(x["single_score"] for x in group) / n
        return {
            "count": n,
            "wa_mean": round(wa_mean, 2),
            "cmav_mean": round(cmav_mean, 2),
            "single_mean": round(s_mean, 2),
            "delta_cmav_vs_wa_per_task": round(cmav_mean - wa_mean, 2),
            "delta_cmav_vs_single_per_task": round(cmav_mean - s_mean, 2),
            "wa_tokens_M": round(wa_tok / 1e6, 2),
            "cmav_tokens_M": round(cmav_tok / 1e6, 2),
            "token_multiplier_cmav_over_wa": round(cmav_tok / wa_tok, 2) if wa_tok else 0.0,
            "wa_zero_count": sum(1 for x in group if x["wa_score"] <= 1e-6),
            "cmav_zero_count": sum(1 for x in group if x["cmav_score"] <= 1e-6),
            "wa_gt0_rescued_from_zero": sum(1 for x in group if x["wa_score"] <= 1e-6 and x["cmav_score"] > 1e-6),
            "cmav_gt30_gain_count": sum(1 for x in group if x["delta_cmav_vs_wa"] >= 30.0),
            "panels": dict(Counter(x["panel"] for x in group)),
            "file_types": dict(Counter(x["file_type"] for x in group)),
            "labor_buckets": dict(
                Counter("<=1h" if x["labor_h"] <= 1.0 else ("1-2h" if x["labor_h"] <= 2.0 else ">2h") for x in group)
            ),
        }

    alarm_counts: Counter[str] = Counter()
    for x in trig_rows:
        for a in x["alarms"]:
            alarm_counts[a.split(":")[0]] += 1

    payload = {
        "benchmark": "OmegaUse-OfficeVal-Full-100",
        "gate_rule": "0-Param Invariant Gate [F01|F02] (invalid_or_empty OR preservation_alarm)",
        "models_observed": sorted(models_observed),
        "model_lock_verified": sorted(models_observed) == ["deepseek-v4.1-flash"],
        "stay_single_v0": _summarize(stay_rows),
        "escalate_multi_v_ge_1": {
            **_summarize(trig_rows),
            "f01_only": sum(1 for x in trig_rows if x["f01_invalid"] and not x["f02_alarm"]),
            "f02_only": sum(1 for x in trig_rows if x["f02_alarm"] and not x["f01_invalid"]),
            "both_f01_f02": sum(1 for x in trig_rows if x["f01_invalid"] and x["f02_alarm"]),
            "alarm_types": dict(alarm_counts),
        },
        "stay_single_tasks": stay_rows,
        "escalate_multi_tasks": trig_rows,
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} | stay={len(stay_rows)} trig={len(trig_rows)} model_lock={payload['model_lock_verified']}")
    print("Stay 69:", json.dumps(payload["stay_single_v0"], ensure_ascii=False))
    print("Trig 31:", json.dumps(payload["escalate_multi_v_ge_1"], ensure_ascii=False))


if __name__ == "__main__":
    main()
