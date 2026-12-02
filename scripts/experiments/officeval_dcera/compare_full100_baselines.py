"""Aggregate Full-100 (`n=100`, 300 baseline runs) classic multi-agent baselines vs Single v2 & C-MAV v2.1."""

from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
FULL100_PATH = REPO / "outputs" / "officeval-full100-summary-20261127.json"
GATE_AUDIT_PATH = REPO / "outputs" / "officeval-full100-gate-split-audit-20261129.json"
BASELINES_DIR = REPO / "outputs" / "officeval-baselines-full100-20261129"
EXPECTED_MODEL = "deepseek-v4.1-flash"

PANEL_DIRS = {
    "FIX20": REPO / "outputs" / "officeval-cmav-v2-fix20-20261126",
    "HOLDOUT20": REPO / "outputs" / "officeval-cmav-v21-holdout20-20261126",
    "REMAIN60": REPO / "outputs" / "officeval-cmav-v21-remain60-20261127",
}
BASELINE_ARMS = ("plan_exec", "actor_critic", "homo_bon")


def _bootstrap(deltas: list[float], n_boot: int = 10000, seed: int = 42) -> dict[str, float]:
    if not deltas:
        return {"ci_lo": 0.0, "ci_hi": 0.0, "p_gt_0": 0.0}
    rng = random.Random(seed)
    n = len(deltas)
    means = sorted(sum(deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    p_gt_0 = sum(1 for m in means if m > 0) / n_boot
    return {
        "ci_lo": round(means[int(0.025 * n_boot)], 2),
        "ci_hi": round(means[int(0.975 * n_boot)], 2),
        "p_gt_0": round(p_gt_0 * 100, 1),
    }


def _labor_bucket(labor_h: float) -> str:
    if labor_h <= 1.0 + 1e-9:
        return "<=1h"
    if labor_h <= 2.0 + 1e-9:
        return "1-2h"
    return ">2h"


def _compute_metrics(
    *,
    scores: list[float],
    tokens: list[int],
    calls: list[float],
    rows: list[dict[str, Any]],
    base_scores: list[float],
    sum_single_tokens: int,
    multi_flags: list[bool] | None = None,
) -> dict[str, Any]:
    n = len(rows)
    w_lab = sum(r["labor_min"] for r in rows)
    w_prc = sum(r["price_usd"] for r in rows)
    eq = sum(scores) / n
    lab_w = sum(s * r["labor_min"] for s, r in zip(scores, rows, strict=True)) / w_lab if w_lab else 0.0
    prc_w = sum(s * r["price_usd"] for s, r in zip(scores, rows, strict=True)) / w_prc if w_prc else 0.0
    tot_tok = sum(tokens)
    deltas = [s - b for s, b in zip(scores, base_scores, strict=True)]

    by_bucket: dict[str, list[float]] = defaultdict(list)
    by_ftype: dict[str, list[float]] = defaultdict(list)
    by_domain: dict[str, list[float]] = defaultdict(list)
    for s, r in zip(scores, rows, strict=True):
        by_bucket[_labor_bucket(r["labor_h"])].append(s)
        by_ftype[r["file_type"]].append(s)
        by_domain[r["domain"]].append(s)

    multi_rate = round(sum(1 for m in multi_flags if m) / n * 100.0, 1) if multi_flags is not None else None
    return {
        "n_valid": n,
        "multi_rate_pct": multi_rate,
        "equal_mean": round(eq, 2),
        "delta_vs_single": round(sum(deltas) / n, 2),
        "wins_vs_single": sum(1 for d in deltas if d > 1e-6),
        "ties_vs_single": sum(1 for d in deltas if abs(d) <= 1e-6),
        "losses_vs_single": sum(1 for d in deltas if d < -1e-6),
        "bootstrap": _bootstrap(deltas),
        "labor_w": round(lab_w, 2),
        "price_w": round(prc_w, 2),
        "zero_pct": round(sum(1 for s in scores if s <= 1e-6) / n * 100.0, 1),
        "gt50_pct": round(sum(1 for s in scores if s > 50.0) / n * 100.0, 1),
        "gt80_pct": round(sum(1 for s in scores if s > 80.0) / n * 100.0, 1),
        "tokens_M": round(tot_tok / 1e6, 2),
        "total_tokens": tot_tok,
        "rel_cost_vs_single": round(tot_tok / sum_single_tokens, 2) if sum_single_tokens else 0.0,
        "mean_calls": round(sum(calls) / n, 2),
        "by_labor_bucket": {b: {"n": len(v), "mean": round(sum(v) / len(v), 2)} for b, v in sorted(by_bucket.items())},
        "by_file_type": {ft: {"n": len(v), "mean": round(sum(v) / len(v), 2)} for ft, v in sorted(by_ftype.items())},
        "by_domain": {dm: {"n": len(v), "mean": round(sum(v) / len(v), 2)} for dm, v in sorted(by_domain.items())},
    }


def _summarize_panel(
    panel_rows: list[dict[str, Any]],
    *,
    baseline_data: dict[str, dict[str, dict[str, Any]]],
    status_ok_map: dict[tuple[str, str], bool],
    dim1_err_map: dict[tuple[str, str], bool],
    pdr_components: dict[str, dict[str, float]],
    cmav_calls: dict[str, int],
    wa_calls: dict[str, int],
    single_calls: dict[str, int],
) -> dict[str, Any]:
    tasks = [r["task"] for r in panel_rows]
    base_scores = [float(r["single"]) for r in panel_rows]
    sum_single_tokens = sum(int(r["s_tok"]) for r in panel_rows)

    def _inv_trig(tid: str, keys: tuple[str, ...]) -> bool:
        comp = pdr_components[tid]
        return any(float(comp.get(k, 0.0)) > 0.0 for k in keys)

    policies: dict[str, Any] = {}
    policies["single_v2"] = _compute_metrics(
        scores=base_scores,
        tokens=[int(r["s_tok"]) for r in panel_rows],
        calls=[float(single_calls[t]) for t in tasks],
        rows=panel_rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[False] * len(tasks),
    )

    for arm in BASELINE_ARMS:
        pol = _compute_metrics(
            scores=[baseline_data[arm][t]["score"] for t in tasks],
            tokens=[baseline_data[arm][t]["total_tokens"] for t in tasks],
            calls=[float(baseline_data[arm][t]["calls_used"]) for t in tasks],
            rows=panel_rows,
            base_scores=base_scores,
            sum_single_tokens=sum_single_tokens,
            multi_flags=[True] * len(tasks),
        )
        ok_scores = [baseline_data[arm][t]["score"] for t in tasks if status_ok_map[(arm, t)]]
        pol["status_ok_count"] = len(ok_scores)
        pol["status_ok_mean"] = round(sum(ok_scores) / len(ok_scores), 2) if ok_scores else 0.0
        pol["dim1_error_tasks"] = [t for t in tasks if dim1_err_map.get((arm, t), False)]
        policies[arm] = pol

    policies["worker_a_only"] = _compute_metrics(
        scores=[float(r["wa"]) for r in panel_rows],
        tokens=[int(r["wa_tok"]) for r in panel_rows],
        calls=[float(wa_calls[t]) for t in tasks],
        rows=panel_rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[False] * len(tasks),
    )

    for key, inv_keys in (
        ("invariant_gate_f01_f02", ("invalid_or_empty", "preservation_alarm")),
        ("invariant_gate_f01_f02_f03", ("invalid_or_empty", "preservation_alarm", "horizon_exhausted")),
    ):
        flags = [_inv_trig(t, inv_keys) for t in tasks]
        policies[key] = _compute_metrics(
            scores=[float(r["cmav"]) if esc else float(r["wa"]) for r, esc in zip(panel_rows, flags, strict=True)],
            tokens=[int(r["c_tok"]) if esc else int(r["wa_tok"]) for r, esc in zip(panel_rows, flags, strict=True)],
            calls=[float(cmav_calls[t]) if esc else float(wa_calls[t]) for t, esc in zip(tasks, flags, strict=True)],
            rows=panel_rows,
            base_scores=base_scores,
            sum_single_tokens=sum_single_tokens,
            multi_flags=flags,
        )

    policies["cmav_v21_always"] = _compute_metrics(
        scores=[float(r["cmav"]) for r in panel_rows],
        tokens=[int(r["c_tok"]) for r in panel_rows],
        calls=[float(cmav_calls[t]) for t in tasks],
        rows=panel_rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[True] * len(tasks),
    )

    pr_flags = [float(r["r_post"]) >= 0.50 for r in panel_rows]
    policies["post_risk_050"] = _compute_metrics(
        scores=[float(r["cmav"]) if esc else float(r["wa"]) for r, esc in zip(panel_rows, pr_flags, strict=True)],
        tokens=[int(r["c_tok"]) if esc else int(r["wa_tok"]) for r, esc in zip(panel_rows, pr_flags, strict=True)],
        calls=[float(cmav_calls[t]) if esc else float(wa_calls[t]) for t, esc in zip(tasks, pr_flags, strict=True)],
        rows=panel_rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=pr_flags,
    )

    policies["oracle_max_ab"] = _compute_metrics(
        scores=[float(r["oracle"]) for r in panel_rows],
        tokens=[int(r["c_tok"]) for r in panel_rows],
        calls=[float(cmav_calls[t]) for t in tasks],
        rows=panel_rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[True] * len(tasks),
    )

    return {"n": len(panel_rows), "policies": policies}


def main() -> None:
    full100 = json.loads(FULL100_PATH.read_text(encoding="utf-8"))
    all_rows: list[dict[str, Any]] = full100["per_task"]
    tasks = [r["task"] for r in all_rows]

    cmav_calls: dict[str, int] = {}
    wa_calls: dict[str, int] = {}
    single_calls: dict[str, int] = {}
    pdr_components: dict[str, dict[str, float]] = {}

    for r in all_rows:
        tid = r["task"]
        pdir = PANEL_DIRS[r["panel"]]
        s_res = json.loads((pdir / "single" / tid / "result.json").read_text(encoding="utf-8"))
        c_res = json.loads((pdir / "cmav" / tid / "result.json").read_text(encoding="utf-8"))
        single_calls[tid] = int(s_res["calls_used"])
        cmav_calls[tid] = int(c_res["calls_used"])
        pdr_components[tid] = dict(c_res["routing"]["post_draft_risk_a"]["components"])
        wa_calls[tid] = sum(
            1 for st in (c_res.get("steps") or []) if st.get("worker") == "A" or st.get("role") == "grounding_specialist"
        )

    baseline_data: dict[str, dict[str, dict[str, Any]]] = {arm: {} for arm in BASELINE_ARMS}
    status_ok_map: dict[tuple[str, str], bool] = {}
    dim1_err_map: dict[tuple[str, str], bool] = {}
    models_observed: set[str] = set()
    missing_or_invalid: list[str] = []

    for arm in BASELINE_ARMS:
        for tid in tasks:
            r_path = BASELINES_DIR / arm / tid / "result.json"
            g_path = BASELINES_DIR / arm / tid / "grade.json"
            if not r_path.is_file() or not g_path.is_file():
                missing_or_invalid.append(f"{arm}/{tid}:missing_file")
                continue
            r = json.loads(r_path.read_text(encoding="utf-8"))
            g = json.loads(g_path.read_text(encoding="utf-8"))
            norm = g.get("normalized")
            official = g.get("official") or {}
            if norm is not None:
                score_val = round(float(norm) * 100.0, 2)
                status_ok_map[(arm, tid)] = True
                dim1_err_map[(arm, tid)] = False
            elif (not official.get("dim1_pass")) and float(official.get("total_score") or 0.0) == 0.0 and official.get("status") == "error":
                score_val = 0.0
                status_ok_map[(arm, tid)] = False
                dim1_err_map[(arm, tid)] = True
            else:
                missing_or_invalid.append(f"{arm}/{tid}:normalized_none")
                continue

            if r.get("model"):
                models_observed.add(str(r["model"]))
            for rec in r.get("receipts") or []:
                if rec.get("model"):
                    models_observed.add(str(rec["model"]))

            baseline_data[arm][tid] = {
                "score": score_val,
                "total_tokens": int(r.get("total_tokens") or 0),
                "calls_used": int(r.get("calls_used") or 0),
                "elapsed_ms": int(r.get("elapsed_ms") or 0),
                "routing": r.get("routing") or {},
                "audit_verdict": r.get("audit_verdict") or {},
                "status": r.get("status"),
            }

    if missing_or_invalid:
        raise RuntimeError(f"Incomplete Full-100 baseline results ({len(missing_or_invalid)}): {missing_or_invalid[:20]}")

    panels = {
        "ALL100": all_rows,
        "UNSEEN80": [r for r in all_rows if r["panel"] in {"HOLDOUT20", "REMAIN60"}],
        "FIX20": [r for r in all_rows if r["panel"] == "FIX20"],
        "HOLDOUT20": [r for r in all_rows if r["panel"] == "HOLDOUT20"],
        "REMAIN60": [r for r in all_rows if r["panel"] == "REMAIN60"],
    }
    panel_summaries = {
        pname: _summarize_panel(
            prows,
            baseline_data=baseline_data,
            status_ok_map=status_ok_map,
            dim1_err_map=dim1_err_map,
            pdr_components=pdr_components,
            cmav_calls=cmav_calls,
            wa_calls=wa_calls,
            single_calls=single_calls,
        )
        for pname, prows in panels.items()
    }

    plan_subs = [len((baseline_data["plan_exec"][t]["routing"].get("plan") or {}).get("subtasks") or []) for t in tasks]
    plan_subs_gt2h = [
        len((baseline_data["plan_exec"][r["task"]]["routing"].get("plan") or {}).get("subtasks") or [])
        for r in all_rows
        if r["labor_h"] > 2.0
    ]
    ac_rounds = [len((baseline_data["actor_critic"][t]["audit_verdict"] or {}).get("critiques") or []) + 1 for t in tasks]

    gate_audit = json.loads(GATE_AUDIT_PATH.read_text(encoding="utf-8")) if GATE_AUDIT_PATH.is_file() else {}
    out = {
        "benchmark": "OmegaUse-OfficeVal-Full-100",
        "total_unique_tasks": len(tasks),
        "total_baseline_runs": len(tasks) * len(BASELINE_ARMS),
        "models_observed": sorted(models_observed),
        "model_lock_verified": sorted(models_observed) == [EXPECTED_MODEL],
        "gate_split_audit_summary": {
            "stay_single_v0": gate_audit.get("stay_single_v0"),
            "escalate_multi_v_ge_1": gate_audit.get("escalate_multi_v_ge_1"),
        },
        "telemetry": {
            "plan_exec_mean_subtasks": round(sum(plan_subs) / len(plan_subs), 2),
            "plan_exec_mean_subtasks_gt2h": round(sum(plan_subs_gt2h) / len(plan_subs_gt2h), 2) if plan_subs_gt2h else 0.0,
            "actor_critic_mean_rounds": round(sum(ac_rounds) / len(ac_rounds), 2),
        },
        "panels": panel_summaries,
    }
    out_path = BASELINES_DIR / "comparison_full100_summary.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved {out_path} | model_lock_verified={out['model_lock_verified']} | models={out['models_observed']}")
    for k, m in panel_summaries["ALL100"]["policies"].items():
        b = m["by_labor_bucket"]
        b_str = " | ".join(f"{bk}={bv['mean']:.2f}(n={bv['n']})" for bk, bv in sorted(b.items()))
        ci = m["bootstrap"]
        print(
            f"{k:26s} Eq={m['equal_mean']:5.2f} ({m['delta_vs_single']:+5.2f}, CI[{ci['ci_lo']:+.2f},{ci['ci_hi']:+.2f}], P>0={ci['p_gt_0']}%) | "
            f"LabW={m['labor_w']:5.2f} | Zero={m['zero_pct']:4.1f}% | >50={m['gt50_pct']:4.1f}% | "
            f"Tok={m['tokens_M']:5.2f}M ({m['rel_cost_vs_single']:.2f}x) | {b_str}"
        )


if __name__ == "__main__":
    main()
