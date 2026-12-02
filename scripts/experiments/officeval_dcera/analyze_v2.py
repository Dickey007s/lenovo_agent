"""Comprehensive v2 Forensic, Ablation, and Quantitative Single-vs-Multi Pareto Analyzer.

Grades Worker A and Worker B isolated candidates (if not already graded), computes
equal-weight / human-labor-time-weighted / price-proxy-weighted scores, measures
Pairwise Judge accuracy, and evaluates the exact Score-vs-Token Pareto frontier of
Adaptive C-MAV v2 gating (C_pre + R_post) vs Always-Single and Always-Multi.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
SCRIPTS_EXP = REPO / "scripts/experiments"
if str(SCRIPTS_EXP) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_EXP))

from officeval_rg_grade import grade_new  # noqa: E402

DATA = REPO / "outputs/ov-full-data"
UPSTREAM = REPO / "outputs/officeval-full-20261123/upstream"


def _grade_candidate(tid: str, cand_dir: Path, grade_cache: Path) -> float | None:
    if grade_cache.is_file():
        g = json.loads(grade_cache.read_text(encoding="utf-8"))
        return None if g.get("normalized") is None else float(g["normalized"]) * 100.0
    files = {p.name: "" for p in sorted(cand_dir.iterdir()) if p.is_file()} if cand_dir.is_dir() else {}
    res = {"status": "submitted" if files else "no_submission", "files": files}
    # grade_new expects folder / "delivery"
    tmp_parent = grade_cache.parent
    delivery_link = tmp_parent / "delivery"
    if not delivery_link.exists():
        import shutil
        if cand_dir.is_dir():
            shutil.copytree(cand_dir, delivery_link)
        else:
            delivery_link.mkdir(parents=True, exist_ok=True)
    g = grade_new(tid, res, tmp_parent, UPSTREAM)
    grade_cache.write_text(json.dumps(g, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return None if g.get("normalized") is None else float(g["normalized"]) * 100.0


def _weighted_means(scores: dict[str, float], meta: dict[str, dict[str, Any]]) -> dict[str, float]:
    tids = sorted(scores)
    if not tids:
        return {"equal": 0.0, "labor_w": 0.0, "price_w": 0.0}
    eq = sum(scores[t] for t in tids) / len(tids)
    w_lab = sum(float(meta[t]["human_labor_time"]) for t in tids)
    w_prc = sum(float(meta[t]["task_price_proxy"]) for t in tids)
    lab = sum(scores[t] * float(meta[t]["human_labor_time"]) for t in tids) / w_lab if w_lab else 0.0
    prc = sum(scores[t] * float(meta[t]["task_price_proxy"]) for t in tids) / w_prc if w_prc else 0.0
    return {"equal": round(eq, 2), "labor_w": round(lab, 2), "price_w": round(prc, 2)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    out_root: Path = args.out

    summary = json.loads((out_root / "summary.json").read_text(encoding="utf-8"))
    tasks: list[str] = summary["tasks"]
    meta = {tid: json.loads((DATA / "tasks" / f"{tid}.json").read_text(encoding="utf-8")) for tid in tasks}

    single_scores = summary["arms"]["single"]["scores"]
    cmav_scores = summary["arms"]["cmav"]["scores"]
    common = [t for t in tasks if single_scores.get(t) is not None and cmav_scores.get(t) is not None]

    # Grade Worker A & Worker B isolated candidates on common tasks
    wa_scores: dict[str, float] = {}
    wb_scores: dict[str, float] = {}
    judge_scores: dict[str, float] = {}
    wa_tokens: dict[str, int] = {}
    cmav_tokens: dict[str, int] = {}
    single_tokens: dict[str, int] = {}
    c_pre_map: dict[str, float] = {}
    r_post_map: dict[str, float] = {}

    judge_correct = 0
    judge_nontie = 0

    rows: list[dict[str, Any]] = []
    for tid in common:
        s_res = json.loads((out_root / "single" / tid / "result.json").read_text(encoding="utf-8"))
        c_res = json.loads((out_root / "cmav" / tid / "result.json").read_text(encoding="utf-8"))
        single_tokens[tid] = int(s_res.get("total_tokens", 0))
        cmav_tokens[tid] = int(c_res.get("total_tokens", 0))

        cmav_dir = out_root / "cmav" / tid
        sa = _grade_candidate(tid, cmav_dir / "worker_A" / "candidate", cmav_dir / "worker_A" / "grade_a.json")
        sb = _grade_candidate(tid, cmav_dir / "worker_B" / "candidate", cmav_dir / "worker_B" / "grade_b.json")
        sa_v = 0.0 if sa is None else sa
        sb_v = 0.0 if sb is None else sb
        wa_scores[tid] = sa_v
        wb_scores[tid] = sb_v

        routing = c_res.get("routing") or {}
        pj = routing.get("pairwise_judge") or {}
        winner = pj.get("winner") or "A"
        j_sc = sa_v if winner == "A" else sb_v
        judge_scores[tid] = j_sc

        if abs(sa_v - sb_v) > 1e-6:
            judge_nontie += 1
            if (winner == "A" and sa_v > sb_v) or (winner == "B" and sb_v > sa_v):
                judge_correct += 1

        c_pre = float((routing.get("complexity_profile") or {}).get("c_pre", 0.0))
        r_post = float((routing.get("post_draft_risk_a") or {}).get("r_post", 1.0))
        c_pre_map[tid] = c_pre
        r_post_map[tid] = r_post

        # Estimate Worker A token share cleanly from call fraction (grounding + worker A calls / total calls)
        wa_calls = sum(1 for st in (c_res.get("steps") or []) if st.get("worker") == "A" or st.get("role") == "grounding_specialist")
        tot_calls = max(1, int(c_res.get("calls_used", 1)))
        wa_tokens[tid] = int(cmav_tokens[tid] * (wa_calls / tot_calls))

        rows.append({
            "task": tid,
            "labor_h": round(meta[tid]["human_labor_time"] / 60.0, 2),
            "c_pre": round(c_pre, 2),
            "r_post": round(r_post, 2),
            "single": round(float(single_scores[tid]), 2),
            "wa": round(sa_v, 2),
            "wb": round(sb_v, 2),
            "judge": round(j_sc, 2),
            "cmav": round(float(cmav_scores[tid]), 2),
            "delta": round(float(cmav_scores[tid]) - float(single_scores[tid]), 2),
            "winner": winner,
            "s_tok": single_tokens[tid],
            "c_tok": cmav_tokens[tid],
        })

    s_map = {t: float(single_scores[t]) for t in common}
    c_map = {t: float(cmav_scores[t]) for t in common}
    oracle_map = {t: max(wa_scores[t], wb_scores[t]) for t in common}

    # Sweep Adaptive C-MAV Pareto frontier using frozen C_pre and R_post(Y_A)
    pareto: list[dict[str, Any]] = []
    for pre_thr, post_thr, label in [
        (0.00, 0.00, "Always Multi (C-MAV v2)"),
        (0.55, 0.25, "Adaptive (pre=0.55, post=0.25)"),
        (0.60, 0.35, "Adaptive Default (pre=0.60, post=0.35)"),
        (0.65, 0.45, "Adaptive Conservative (pre=0.65, post=0.45)"),
        (1.01, 0.35, "Post-Risk Only (post=0.35)"),
        (1.01, 0.50, "Post-Risk Strict (post=0.50)"),
        (1.01, 1.01, "Worker A Only (Preservation Single)"),
    ]:
        sel_scores: dict[str, float] = {}
        tot_tok = 0
        escalated = 0
        for t in common:
            use_multi = (c_pre_map[t] >= pre_thr) or (r_post_map[t] >= post_thr)
            if use_multi:
                sel_scores[t] = c_map[t]
                tot_tok += cmav_tokens[t]
                escalated += 1
            else:
                sel_scores[t] = wa_scores[t]
                tot_tok += wa_tokens[t]
        wm = _weighted_means(sel_scores, meta)
        pareto.append({
            "policy": label,
            "multi_rate": f"{escalated}/{len(common)} ({escalated/len(common)*100:.0f}%)",
            **wm,
            "tokens_M": round(tot_tok / 1e6, 2),
            "tok_vs_single": f"{tot_tok / max(1, sum(single_tokens.values())):.2f}x",
        })

    # Also compute bucketed Single vs C-MAV by labor_h
    buckets: dict[str, list[tuple[float, float]]] = {}
    for r in rows:
        h = r["labor_h"]
        bk = "<=1h" if h <= 1.0 else ("1-2h" if h <= 2.0 else ">2h")
        buckets.setdefault(bk, []).append((r["single"], r["cmav"]))

    report = {
        "common_tasks": len(common),
        "single_v2": {**_weighted_means(s_map, meta), "tokens_M": round(sum(single_tokens.values()) / 1e6, 2)},
        "worker_a": _weighted_means(wa_scores, meta),
        "worker_b": _weighted_means(wb_scores, meta),
        "pairwise_judge_only": _weighted_means(judge_scores, meta),
        "cmav_v2_full": {**_weighted_means(c_map, meta), "tokens_M": round(sum(cmav_tokens.values()) / 1e6, 2)},
        "oracle_max_ab": _weighted_means(oracle_map, meta),
        "judge_accuracy_nontie": f"{judge_correct}/{judge_nontie} ({judge_correct/max(1, judge_nontie)*100:.1f}%)",
        "by_labor_bucket": {
            bk: {
                "n": len(vs),
                "single": round(sum(x[0] for x in vs) / len(vs), 2),
                "cmav": round(sum(x[1] for x in vs) / len(vs), 2),
                "delta": round(sum(x[1] - x[0] for x in vs) / len(vs), 2),
            }
            for bk, vs in buckets.items()
        },
        "adaptive_pareto": pareto,
        "per_task": rows,
    }
    out_path = out_root / "v2_analysis.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
