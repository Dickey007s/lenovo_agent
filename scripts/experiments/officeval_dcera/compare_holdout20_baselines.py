"""Aggregate and compare HOLDOUT20 classic Multi-Agent baselines vs Single v2 & C-MAV v2.1."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
MANIFEST_PATH = REPO / "outputs" / "officeval-holdout20-manifest-20261126.json"
FULL100_PATH = REPO / "outputs" / "officeval-full100-summary-20261127.json"
CMAV_DIR = REPO / "outputs" / "officeval-cmav-v21-holdout20-20261126"
BASELINES_DIR = REPO / "outputs" / "officeval-baselines-holdout20-20261129"
EXPECTED_MODEL = "deepseek-v4.1-flash"


def _labor_bucket(labor_h: float) -> str:
    if labor_h <= 1.0 + 1e-9:
        return "<=1h"
    if labor_h <= 2.0 + 1e-9:
        return "1-2h"
    return ">2h"


def _compute_policy_metrics(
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
    for s, r in zip(scores, rows, strict=True):
        by_bucket[_labor_bucket(r["labor_h"])].append(s)
        by_ftype[r["file_type"]].append(s)

    multi_rate = (
        round(sum(1 for m in multi_flags if m) / n * 100.0, 1)
        if multi_flags is not None
        else None
    )

    return {
        "n_valid": n,
        "multi_rate_pct": multi_rate,
        "equal_mean": round(eq, 2),
        "delta_vs_single": round(sum(deltas) / n, 2),
        "wins_vs_single": sum(1 for d in deltas if d > 1e-6),
        "ties_vs_single": sum(1 for d in deltas if abs(d) <= 1e-6),
        "losses_vs_single": sum(1 for d in deltas if d < -1e-6),
        "labor_w": round(lab_w, 2),
        "price_w": round(prc_w, 2),
        "zero_pct": round(sum(1 for s in scores if s <= 1e-6) / n * 100.0, 1),
        "gt50_pct": round(sum(1 for s in scores if s > 50.0) / n * 100.0, 1),
        "gt80_pct": round(sum(1 for s in scores if s > 80.0) / n * 100.0, 1),
        "tokens_M": round(tot_tok / 1e6, 2),
        "total_tokens": tot_tok,
        "rel_cost_vs_single": round(tot_tok / sum_single_tokens, 2) if sum_single_tokens else 0.0,
        "mean_calls": round(sum(calls) / n, 2),
        "by_labor_bucket": {
            b: {"n": len(vals), "mean": round(sum(vals) / len(vals), 2)}
            for b, vals in sorted(by_bucket.items())
        },
        "by_file_type": {
            ft: {"n": len(vals), "mean": round(sum(vals) / len(vals), 2)}
            for ft, vals in sorted(by_ftype.items())
        },
    }


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    tasks: list[str] = list(manifest["tasks"])

    full100 = json.loads(FULL100_PATH.read_text(encoding="utf-8"))
    per_task_by_id = {row["task"]: row for row in full100["per_task"] if row["panel"] == "HOLDOUT20"}
    missing_full = [t for t in tasks if t not in per_task_by_id]
    if missing_full:
        raise RuntimeError(f"Missing HOLDOUT20 tasks in full100 summary: {missing_full}")

    cmav_calls: dict[str, int] = {}
    wa_calls: dict[str, int] = {}
    single_calls: dict[str, int] = {}
    pdr_components: dict[str, dict[str, float]] = {}

    for tid in tasks:
        s_res = json.loads((CMAV_DIR / "single" / tid / "result.json").read_text(encoding="utf-8"))
        single_calls[tid] = int(s_res["calls_used"])

        c_res = json.loads((CMAV_DIR / "cmav" / tid / "result.json").read_text(encoding="utf-8"))
        cmav_calls[tid] = int(c_res["calls_used"])
        pdr_components[tid] = dict(c_res["routing"]["post_draft_risk_a"]["components"])
        wa_steps = [st for st in c_res.get("steps", []) if st.get("worker") == "A"]
        wa_calls[tid] = len(wa_steps)

    baseline_arms = ("plan_exec", "actor_critic", "homo_bon")
    baseline_data: dict[str, dict[str, dict[str, Any]]] = {arm: {} for arm in baseline_arms}
    models_observed: set[str] = set()
    missing_or_invalid: list[str] = []
    status_ok_counts: dict[str, int] = {arm: 0 for arm in baseline_arms}
    status_ok_scores: dict[str, list[float]] = {arm: [] for arm in baseline_arms}
    dim1_error_tasks: dict[str, list[str]] = {arm: [] for arm in baseline_arms}

    for arm in baseline_arms:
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
                status_ok_counts[arm] += 1
                status_ok_scores[arm].append(score_val)
            elif official.get("dim1_pass") is False and float(official.get("total_score") or 0.0) == 0.0:
                score_val = 0.0
                dim1_error_tasks[arm].append(tid)
            else:
                missing_or_invalid.append(f"{arm}/{tid}:normalized_none")
                continue
            receipts = r.get("receipts") or []
            for rec in receipts:
                if rec.get("model"):
                    models_observed.add(str(rec["model"]))
            if r.get("model"):
                models_observed.add(str(r["model"]))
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
        raise RuntimeError(f"Incomplete baseline results: {missing_or_invalid}")

    rows = [per_task_by_id[tid] for tid in tasks]
    base_scores = [float(r["single"]) for r in rows]
    sum_single_tokens = sum(int(r["s_tok"]) for r in rows)

    def _invariant_trigger(tid: str, keys: tuple[str, ...]) -> bool:
        comp = pdr_components[tid]
        return any(float(comp.get(k, 0.0)) > 0.0 for k in keys)

    policies: dict[str, dict[str, Any]] = {}
    policies["single_v2"] = _compute_policy_metrics(
        scores=base_scores,
        tokens=[int(r["s_tok"]) for r in rows],
        calls=[float(single_calls[t]) for t in tasks],
        rows=rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[False] * len(tasks),
    )

    for arm in baseline_arms:
        pol = _compute_policy_metrics(
            scores=[baseline_data[arm][t]["score"] for t in tasks],
            tokens=[baseline_data[arm][t]["total_tokens"] for t in tasks],
            calls=[float(baseline_data[arm][t]["calls_used"]) for t in tasks],
            rows=rows,
            base_scores=base_scores,
            sum_single_tokens=sum_single_tokens,
            multi_flags=[True] * len(tasks),
        )
        ok_cnt = status_ok_counts[arm]
        pol["status_ok_count"] = ok_cnt
        pol["status_ok_mean"] = round(sum(status_ok_scores[arm]) / ok_cnt, 2) if ok_cnt else 0.0
        pol["dim1_error_tasks"] = dim1_error_tasks[arm]
        policies[arm] = pol

    policies["worker_a_only"] = _compute_policy_metrics(
        scores=[float(r["wa"]) for r in rows],
        tokens=[int(r["wa_tok"]) for r in rows],
        calls=[float(wa_calls[t]) for t in tasks],
        rows=rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[False] * len(tasks),
    )

    for key, inv_keys in (
        ("invariant_gate_f01_f02", ("invalid_or_empty", "preservation_alarm")),
        ("invariant_gate_f01_f02_f03", ("invalid_or_empty", "preservation_alarm", "horizon_exhausted")),
    ):
        flags = [_invariant_trigger(t, inv_keys) for t in tasks]
        policies[key] = _compute_policy_metrics(
            scores=[float(r["cmav"]) if esc else float(r["wa"]) for r, esc in zip(rows, flags, strict=True)],
            tokens=[int(r["c_tok"]) if esc else int(r["wa_tok"]) for r, esc in zip(rows, flags, strict=True)],
            calls=[float(cmav_calls[t]) if esc else float(wa_calls[t]) for t, esc in zip(tasks, flags, strict=True)],
            rows=rows,
            base_scores=base_scores,
            sum_single_tokens=sum_single_tokens,
            multi_flags=flags,
        )

    policies["cmav_v21_always"] = _compute_policy_metrics(
        scores=[float(r["cmav"]) for r in rows],
        tokens=[int(r["c_tok"]) for r in rows],
        calls=[float(cmav_calls[t]) for t in tasks],
        rows=rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[True] * len(tasks),
    )

    pr_flags = [float(r["r_post"]) >= 0.50 for r in rows]
    policies["post_risk_050"] = _compute_policy_metrics(
        scores=[float(r["cmav"]) if esc else float(r["wa"]) for r, esc in zip(rows, pr_flags, strict=True)],
        tokens=[int(r["c_tok"]) if esc else int(r["wa_tok"]) for r, esc in zip(rows, pr_flags, strict=True)],
        calls=[float(cmav_calls[t]) if esc else float(wa_calls[t]) for t, esc in zip(tasks, pr_flags, strict=True)],
        rows=rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=pr_flags,
    )

    policies["oracle_max_ab"] = _compute_policy_metrics(
        scores=[float(r["oracle"]) for r in rows],
        tokens=[int(r["c_tok"]) for r in rows],
        calls=[float(cmav_calls[t]) for t in tasks],
        rows=rows,
        base_scores=base_scores,
        sum_single_tokens=sum_single_tokens,
        multi_flags=[True] * len(tasks),
    )

    # Telemetry on plan_exec decomposition & actor_critic critique rounds
    plan_subtask_counts: list[int] = []
    plan_subtask_gt2h: list[int] = []
    ac_rounds_list: list[int] = []
    per_task_rows: list[dict[str, Any]] = []
    for r in rows:
        tid = r["task"]
        pe = baseline_data["plan_exec"][tid]
        ac = baseline_data["actor_critic"][tid]
        hb = baseline_data["homo_bon"][tid]
        n_sub = len((pe["routing"].get("plan") or {}).get("subtasks") or [])
        plan_subtask_counts.append(n_sub)
        if r["labor_h"] > 2.0:
            plan_subtask_gt2h.append(n_sub)
        n_crit = len((ac["audit_verdict"] or {}).get("critiques") or [])
        ac_rounds_list.append(n_crit + 1)
        per_task_rows.append({
            "task": tid,
            "domain": r["domain"],
            "file_type": r["file_type"],
            "labor_h": r["labor_h"],
            "labor_bucket": _labor_bucket(r["labor_h"]),
            "single": r["single"],
            "plan_exec": pe["score"],
            "actor_critic": ac["score"],
            "homo_bon": hb["score"],
            "wa": r["wa"],
            "cmav": r["cmav"],
            "inv_f01_f02": r["cmav"] if _invariant_trigger(tid, ("invalid_or_empty", "preservation_alarm")) else r["wa"],
            "post_risk_050": r["cmav"] if r["r_post"] >= 0.50 else r["wa"],
            "plan_subtasks": n_sub,
            "tok_plan_exec": pe["total_tokens"],
            "tok_actor_critic": ac["total_tokens"],
            "tok_homo_bon": hb["total_tokens"],
        })

    out = {
        "panel": "HOLDOUT20",
        "n_tasks": len(tasks),
        "models_observed": sorted(models_observed),
        "model_lock_verified": sorted(models_observed) == [EXPECTED_MODEL],
        "policies": policies,
        "telemetry": {
            "plan_exec_mean_subtasks": round(sum(plan_subtask_counts) / len(plan_subtask_counts), 2),
            "plan_exec_mean_subtasks_gt2h": (
                round(sum(plan_subtask_gt2h) / len(plan_subtask_gt2h), 2) if plan_subtask_gt2h else 0.0
            ),
            "actor_critic_mean_rounds": round(sum(ac_rounds_list) / len(ac_rounds_list), 2),
        },
        "per_task": per_task_rows,
    }
    out_path = BASELINES_DIR / "comparison_summary.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saved {out_path} | model_lock_verified={out['model_lock_verified']} | models={out['models_observed']}")
    for k, m in policies.items():
        buckets = m["by_labor_bucket"]
        b_str = " | ".join(f"{bk}={bv['mean']:.2f}(n={bv['n']})" for bk, bv in buckets.items())
        print(
            f"{k:26s} Eq={m['equal_mean']:5.2f} ({m['delta_vs_single']:+5.2f}) | "
            f"LabW={m['labor_w']:5.2f} | Zero={m['zero_pct']:4.1f}% | >50={m['gt50_pct']:4.1f}% | "
            f"Tok={m['tokens_M']:4.2f}M ({m['rel_cost_vs_single']:.2f}x) | Calls={m['mean_calls']:4.1f} | {b_str}"
        )


if __name__ == "__main__":
    main()
