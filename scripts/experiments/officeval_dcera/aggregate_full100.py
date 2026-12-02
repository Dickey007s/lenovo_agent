"""Full-100 OmegaUse-OfficeVal Official Benchmark Aggregator.

Merges FIX20 (using frozen v2.1 Deep-Diff Judge re-eval), HOLDOUT20, and REMAIN60 into a
single 100-task apples-to-apples report against literature baselines (arXiv:2607.27155v2
Human=27.79, GLM-5.2=17.91; WorkFactory arXiv:2610.37161 DeepSeek-V4.1-Flash=31.43).

Also verifies model lock (100% of API call receipts == deepseek-v4.1-flash).
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "outputs/ov-full-data"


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


def _load_panel(
    panel_name: str,
    root: Path,
    *,
    rejudge_summary: Path | None = None,
) -> tuple[list[dict[str, Any]], set[str]]:
    analysis = json.loads((root / "v2_analysis.json").read_text(encoding="utf-8"))
    rejudge_map: dict[str, dict[str, Any]] = {}
    if rejudge_summary is not None and rejudge_summary.is_file():
        rj = json.loads(rejudge_summary.read_text(encoding="utf-8"))
        rejudge_map = {r["task"]: r for r in rj.get("per_task", [])}

    models_seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    for r in analysis["per_task"]:
        tid = r["task"]
        meta = json.loads((DATA / "tasks" / f"{tid}.json").read_text(encoding="utf-8"))
        s_res = json.loads((root / "single" / tid / "result.json").read_text(encoding="utf-8"))
        c_res = json.loads((root / "cmav" / tid / "result.json").read_text(encoding="utf-8"))

        for res in (s_res, c_res):
            if res.get("model"):
                models_seen.add(str(res["model"]))
            for rc in res.get("receipts") or []:
                if rc.get("model"):
                    models_seen.add(str(rc["model"]))

        wa_calls = sum(
            1 for st in (c_res.get("steps") or [])
            if st.get("worker") == "A" or st.get("role") == "grounding_specialist"
        )
        tot_calls = max(1, int(c_res.get("calls_used", 1)))
        wa_tok = int(int(r["c_tok"]) * (wa_calls / tot_calls))

        cmav_score = float(r["cmav"])
        winner = str(r.get("winner", "A"))
        if tid in rejudge_map:
            rj_row = rejudge_map[tid]
            winner = str(rj_row.get("new_winner", winner))
            cmav_score = float(rj_row.get("new_score", cmav_score))

        # Primary file type from task_files
        exts = sorted({p.suffix.lower() for p in (DATA / "task_files" / tid).glob("*") if p.is_file()})
        primary_type = (
            "Excel" if any(e in {".xlsx", ".xls", ".xlsm", ".csv"} for e in exts)
            else "PPT" if any(e in {".pptx", ".ppt"} for e in exts)
            else "Word" if any(e in {".docx", ".doc"} for e in exts)
            else "Other"
        )

        rows.append({
            "panel": panel_name,
            "task": tid,
            "domain": meta.get("domain") or "Other",
            "intent": meta.get("intent") or "Other",
            "file_type": primary_type,
            "labor_min": float(meta.get("human_labor_time") or 0.0),
            "labor_h": round(float(meta.get("human_labor_time") or 0.0) / 60.0, 2),
            "price_usd": float(meta.get("task_price_proxy") or 0.0),
            "c_pre": float(r["c_pre"]),
            "r_post": float(r["r_post"]),
            "single": float(r["single"]),
            "wa": float(r["wa"]),
            "wb": float(r["wb"]),
            "cmav": cmav_score,
            "oracle": max(float(r["wa"]), float(r["wb"])),
            "winner": winner,
            "s_tok": int(r["s_tok"]),
            "c_tok": int(r["c_tok"]),
            "wa_tok": wa_tok,
        })
    return rows, models_seen


def _summarize_subset(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    if not n:
        return {"n": 0}
    w_lab = sum(r["labor_min"] for r in rows)
    w_prc = sum(r["price_usd"] for r in rows)
    sum_s_tok = sum(r["s_tok"] for r in rows)

    def _metrics(scores: list[float], tokens: list[int], base: list[float] | None = None) -> dict[str, Any]:
        eq = sum(scores) / n
        lab = sum(s * r["labor_min"] for s, r in zip(scores, rows, strict=True)) / w_lab if w_lab else 0.0
        prc = sum(s * r["price_usd"] for s, r in zip(scores, rows, strict=True)) / w_prc if w_prc else 0.0
        # Paper-scale raw weighted sums (sum of s_i/100 * labor_h or * price_usd, matching arXiv:2607.27155v2)
        paper_time_sum = sum((s / 100.0) * (r["labor_min"] / 60.0) for s, r in zip(scores, rows, strict=True))
        paper_price_sum = sum((s / 100.0) * r["price_usd"] for s, r in zip(scores, rows, strict=True))
        zero_pct = sum(1 for s in scores if s <= 1e-6) / n * 100.0
        gt50_pct = sum(1 for s in scores if s > 50.0) / n * 100.0
        gt80_pct = sum(1 for s in scores if s > 80.0) / n * 100.0
        tot_tok = sum(tokens)
        out: dict[str, Any] = {
            "equal": round(eq, 2),
            "labor_w": round(lab, 2),
            "price_w": round(prc, 2),
            "paper_time_sum": round(paper_time_sum, 2),
            "paper_price_sum": round(paper_price_sum, 2),
            "zero_pct": round(zero_pct, 1),
            "gt50_pct": round(gt50_pct, 1),
            "gt80_pct": round(gt80_pct, 1),
            "tokens_M": round(tot_tok / 1e6, 2),
            "tok_vs_single": round(tot_tok / sum_s_tok, 2) if sum_s_tok else 0.0,
        }
        if base is not None:
            deltas = [s - b for s, b in zip(scores, base, strict=True)]
            out["delta_vs_single"] = round(sum(deltas) / n, 2)
            out["wins"] = sum(1 for d in deltas if d > 1e-6)
            out["ties"] = sum(1 for d in deltas if abs(d) <= 1e-6)
            out["losses"] = sum(1 for d in deltas if d < -1e-6)
            out["bootstrap"] = _bootstrap(deltas)
        return out

    s_sc = [r["single"] for r in rows]
    wa_sc = [r["wa"] for r in rows]
    c_sc = [r["cmav"] for r in rows]
    o_sc = [r["oracle"] for r in rows]

    policies: dict[str, Any] = {
        "single_v2": _metrics(s_sc, [r["s_tok"] for r in rows]),
        "worker_a_only": _metrics(wa_sc, [r["wa_tok"] for r in rows], s_sc),
        "cmav_v21_always": _metrics(c_sc, [r["c_tok"] for r in rows], s_sc),
        "oracle_max_ab": _metrics(o_sc, [r["c_tok"] for r in rows], s_sc),
    }

    for key, pre_thr, post_thr in (
        ("adaptive_055_025", 0.55, 0.25),
        ("adaptive_060_035", 0.60, 0.35),
        ("post_risk_035", 1.01, 0.35),
        ("post_risk_050", 1.01, 0.50),
    ):
        sel_sc = []
        sel_tok = []
        esc = 0
        for r in rows:
            if (r["c_pre"] >= pre_thr) or (r["r_post"] >= post_thr):
                sel_sc.append(r["cmav"])
                sel_tok.append(r["c_tok"])
                esc += 1
            else:
                sel_sc.append(r["wa"])
                sel_tok.append(r["wa_tok"])
        m = _metrics(sel_sc, sel_tok, s_sc)
        m["multi_count"] = esc
        m["multi_rate_pct"] = round(esc / n * 100.0, 1)
        policies[key] = m

    # Judge non-tie accuracy
    nontie = [r for r in rows if abs(r["wa"] - r["wb"]) > 1e-6]
    j_ok = sum(
        1 for r in nontie
        if (r["winner"] == "A" and r["wa"] > r["wb"]) or (r["winner"] == "B" and r["wb"] > r["wa"])
    )

    # Breakdowns
    def _group_stats(key_fn: Any) -> dict[str, Any]:
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rows:
            groups[key_fn(r)].append(r)
        res = {}
        for gname, grows in sorted(groups.items()):
            gn = len(grows)
            sm = sum(r["single"] for r in grows) / gn
            cm = sum(r["cmav"] for r in grows) / gn
            pm = sum(r["cmav"] if r["r_post"] >= 0.50 else r["wa"] for r in grows) / gn
            res[gname] = {
                "n": gn,
                "single": round(sm, 2),
                "cmav": round(cm, 2),
                "delta_cmav": round(cm - sm, 2),
                "post_risk_050": round(pm, 2),
                "delta_post_050": round(pm - sm, 2),
            }
        return res

    return {
        "n": n,
        "judge_accuracy_nontie": f"{j_ok}/{len(nontie)} ({round(j_ok / len(nontie) * 100, 1) if nontie else 0.0}%)",
        "policies": policies,
        "by_labor_bucket": _group_stats(
            lambda r: "<=1h" if r["labor_h"] <= 1.0 else ("1-2h" if r["labor_h"] <= 2.0 else ">2h")
        ),
        "by_domain": _group_stats(lambda r: r["domain"]),
        "by_file_type": _group_stats(lambda r: r["file_type"]),
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--fix20", type=Path, default=REPO / "outputs/officeval-cmav-v2-fix20-20261126")
    p.add_argument("--holdout20", type=Path, default=REPO / "outputs/officeval-cmav-v21-holdout20-20261126")
    p.add_argument("--remain60", type=Path, default=REPO / "outputs/officeval-cmav-v21-remain60-20261127")
    p.add_argument("--out", type=Path, default=REPO / "outputs/officeval-full100-summary-20261127.json")
    args = p.parse_args()

    fix_rows, m1 = _load_panel(
        "FIX20", args.fix20, rejudge_summary=args.fix20 / "v21_deepdiff_rejudge_summary.json"
    )
    hold_rows, m2 = _load_panel("HOLDOUT20", args.holdout20)
    rem_rows, m3 = _load_panel("REMAIN60", args.remain60)

    all_rows = fix_rows + hold_rows + rem_rows
    unique_ids = {r["task"] for r in all_rows}
    models = sorted(m1 | m2 | m3)

    report = {
        "total_unique_tasks": len(unique_ids),
        "models_observed": models,
        "model_lock_verified": models == ["deepseek-v4.1-flash"],
        "panels": {
            "FIX20": _summarize_subset(fix_rows),
            "HOLDOUT20": _summarize_subset(hold_rows),
            "REMAIN60": _summarize_subset(rem_rows),
            "UNSEEN80": _summarize_subset(hold_rows + rem_rows),
            "ALL100": _summarize_subset(all_rows),
        },
        "per_task": sorted(all_rows, key=lambda r: r["task"]),
    }
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.out} ({len(unique_ids)} unique tasks, models={models})")
    for pname in ("FIX20", "HOLDOUT20", "REMAIN60", "UNSEEN80", "ALL100"):
        sub = report["panels"][pname]
        pol = sub["policies"]
        print(
            f"\n=== {pname} (n={sub['n']}, judge={sub['judge_accuracy_nontie']}) ===\n"
            f"  Single v2@14    : Eq={pol['single_v2']['equal']:5.2f} | LabW={pol['single_v2']['labor_w']:5.2f} | PrcW={pol['single_v2']['price_w']:5.2f} | Tok={pol['single_v2']['tokens_M']}M (1.00x)\n"
            f"  C-MAV v2.1 (100%): Eq={pol['cmav_v21_always']['equal']:5.2f} ({pol['cmav_v21_always']['delta_vs_single']:+5.2f}) | LabW={pol['cmav_v21_always']['labor_w']:5.2f} | PrcW={pol['cmav_v21_always']['price_w']:5.2f} | Tok={pol['cmav_v21_always']['tokens_M']}M ({pol['cmav_v21_always']['tok_vs_single']}x) | P(>0)={pol['cmav_v21_always']['bootstrap']['p_gt_0']}%\n"
            f"  Post-Risk 0.50  : Eq={pol['post_risk_050']['equal']:5.2f} ({pol['post_risk_050']['delta_vs_single']:+5.2f}) | LabW={pol['post_risk_050']['labor_w']:5.2f} | PrcW={pol['post_risk_050']['price_w']:5.2f} | Multi={pol['post_risk_050']['multi_rate_pct']}% | Tok={pol['post_risk_050']['tokens_M']}M ({pol['post_risk_050']['tok_vs_single']}x) | P(>0)={pol['post_risk_050']['bootstrap']['p_gt_0']}%\n"
            f"  Oracle max(A,B) : Eq={pol['oracle_max_ab']['equal']:5.2f} ({pol['oracle_max_ab']['delta_vs_single']:+5.2f})"
        )


if __name__ == "__main__":
    main()
