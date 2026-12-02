"""Controlled Stage-3 Re-Judging Experiment on Frozen (Worker A, Worker B) Candidates.

Zero modification to frozen Worker A / Worker B outputs. Tests ONLY the upgraded
2-Turn Anti-Truncation Visual + Executable Pairwise Judge on all valid dual-candidate
pairs from `outputs/officeval-cmav-v2-fix20-20261126`.
"""

from __future__ import annotations

import concurrent.futures
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(r"e:\Project\Lenovo CAAI AI Agent")
sys.path.insert(0, str(REPO / "scripts/experiments"))

from officeval_dcera.agents import IMAGE_EXTS  # noqa: E402
from officeval_dcera.cmav import _run_pairwise_judge_and_polish  # noqa: E402
from officeval_dcera.llm_client import load_llm_config  # noqa: E402
from officeval_dcera.sandbox import V2_IMAGE, _cleanup_wsl_keepalive, sha256_file, validate_ooxml_integrity  # noqa: E402

OUT_ROOT = REPO / "outputs/officeval-cmav-v2-fix20-20261126"
DATA = REPO / "outputs/ov-full-data"


def _scan_cand(cand_dir: Path) -> tuple[dict[str, str], dict[str, list[str]]]:
    files: dict[str, str] = {}
    integrity: dict[str, list[str]] = {}
    if not cand_dir.is_dir():
        return files, integrity
    for p in sorted(cand_dir.iterdir()):
        if p.is_file():
            files[p.name] = sha256_file(p)
            ok, issues = validate_ooxml_integrity(p)
            if not ok:
                integrity[p.name] = issues
    return files, integrity


def rejudge_one(row: dict[str, Any]) -> dict[str, Any]:
    tid = row["task"]
    cmav_dir = OUT_ROOT / "cmav" / tid
    rejudge_dir = cmav_dir / "rejudge_v21_deepdiff"
    cache = rejudge_dir / "verdict.json"
    if cache.is_file():
        return json.loads(cache.read_text(encoding="utf-8"))

    cand_a = cmav_dir / "worker_A" / "candidate"
    cand_b = cmav_dir / "worker_B" / "candidate"
    a_files, a_int = _scan_cand(cand_a)
    b_files, b_int = _scan_cand(cand_b)

    # Skip trivial cases where <=1 candidate is valid or scores are identical only if not both valid
    if not (a_files and not a_int and b_files and not b_int) or a_files == b_files:
        w = row["winner"]
        out = {
            "task": tid,
            "wa": row["wa"],
            "wb": row["wb"],
            "old_winner": row["winner"],
            "new_winner": w,
            "probe_parsed": False,
            "reason": "skipped_single_or_identical",
            "judge_tokens": 0,
        }
        rejudge_dir.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return out

    task = json.loads((DATA / "tasks" / f"{tid}.json").read_text(encoding="utf-8"))
    input_dir = DATA / "task_files" / tid
    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]
    cfg = load_llm_config(REPO, thinking_override="enabled")

    wa = {"cand_dir": cand_a, "files": a_files, "integrity": a_int, "history": []}
    wb = {"cand_dir": cand_b, "files": b_files, "integrity": b_int, "history": []}
    receipts: list[Any] = []
    steps: list[dict[str, Any]] = []

    # max_calls=2 -> Turn 1 Deep OOXML Diff + Visuals (direct verdict OR 1 focused probe + Turn 2 verdict)
    _, judge_summary, _, _, calls_used = _run_pairwise_judge_and_polish(
        instruction=task["instruction"],
        input_dir=input_dir,
        input_files=input_files,
        input_images=input_images,
        wa=wa,
        wb=wb,
        run_dir=rejudge_dir,
        delivery_dir=rejudge_dir / "delivery",
        cfg=cfg,
        image=V2_IMAGE,
        calls_used=0,
        max_calls=2,
        all_receipts=receipts,
        steps=steps,
    )
    new_w = judge_summary.get("winner") or "A"
    out = {
        "task": tid,
        "wa": row["wa"],
        "wb": row["wb"],
        "old_winner": row["winner"],
        "new_winner": new_w,
        "old_score": row["cmav"],
        "new_score": row["wa"] if new_w == "A" else row["wb"],
        "probe_parsed": bool(judge_summary.get("probe")),
        "calls": calls_used,
        "judge_tokens": sum(r.total_tokens for r in receipts),
        "reason": judge_summary.get("reason"),
        "probe": judge_summary.get("probe"),
    }
    cache.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[REJUDGE] {tid} A={row['wa']:5.1f} B={row['wb']:5.1f} | old={row['winner']} -> new={new_w} | parsed={out['probe_parsed']} | {str(out['reason'])[:60]}", flush=True)
    return out


def main() -> None:
    an = json.loads((OUT_ROOT / "v2_analysis.json").read_text(encoding="utf-8"))
    meta = {r["task"]: json.loads((DATA / "tasks" / f"{r['task']}.json").read_text(encoding="utf-8")) for r in an["per_task"]}
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(rejudge_one, an["per_task"]))
    finally:
        _cleanup_wsl_keepalive()

    # Compute exact metrics: Equal, Labor-W, Price-W, Judge Accuracy, and Adaptive Pareto!
    n = len(results)
    old_mean = sum(r["wa"] if r["old_winner"] == "A" else r["wb"] for r in results) / n
    new_scores = {r["task"]: (r["wa"] if r["new_winner"] == "A" else r["wb"]) for r in results}
    new_mean = sum(new_scores.values()) / n

    w_lab = sum(meta[t]["human_labor_time"] for t in new_scores)
    w_prc = sum(meta[t]["task_price_proxy"] for t in new_scores)
    new_lab = sum(new_scores[t] * meta[t]["human_labor_time"] for t in new_scores) / w_lab
    new_prc = sum(new_scores[t] * meta[t]["task_price_proxy"] for t in new_scores) / w_prc

    nontie = [r for r in results if abs(r["wa"] - r["wb"]) > 1e-6]
    acc = sum(1 for r in nontie if (r["new_winner"] == "A" and r["wa"] > r["wb"]) or (r["new_winner"] == "B" and r["wb"] > r["wa"]))
    parsed_cnt = sum(1 for r in results if r["probe_parsed"])

    # Also compute Adaptive Pareto with upgraded 2-turn Judge!
    row_by_tid = {r["task"]: r for r in an["per_task"]}
    pareto = []
    tot_single_tok = sum(r["s_tok"] for r in an["per_task"])
    for pre_thr, post_thr, label in [
        (0.00, 0.00, "Always Multi (C-MAV v2 + 2-Turn Judge)"),
        (0.55, 0.25, "Adaptive (pre=0.55, post=0.25)"),
        (0.60, 0.35, "Adaptive Default (pre=0.60, post=0.35)"),
        (0.65, 0.45, "Adaptive Conservative (pre=0.65, post=0.45)"),
        (1.01, 0.35, "Post-Risk Only (post=0.35)"),
    ]:
        sel = {}
        tok = 0
        esc = 0
        for r in results:
            tid = r["task"]
            ar = row_by_tid[tid]
            use_m = (ar["c_pre"] >= pre_thr) or (ar["r_post"] >= post_thr)
            if use_m:
                sel[tid] = new_scores[tid]
                tok += ar["c_tok"]
                esc += 1
            else:
                sel[tid] = ar["wa"]
                # Worker A only share
                tok += int(ar["c_tok"] * 0.46)
        eq = sum(sel.values()) / n
        lb = sum(sel[t] * meta[t]["human_labor_time"] for t in sel) / w_lab
        pr = sum(sel[t] * meta[t]["task_price_proxy"] for t in sel) / w_prc
        pareto.append({
            "policy": label,
            "multi_rate": f"{esc}/{n} ({esc/n*100:.0f}%)",
            "equal": round(eq, 2),
            "labor_w": round(lb, 2),
            "price_w": round(pr, 2),
            "tokens_M": round(tok / 1e6, 2),
            "tok_vs_single": f"{tok / tot_single_tok:.2f}x",
        })

    # Paired bootstrap vs Single v2@14
    import random
    deltas = [new_scores[r["task"]] - row_by_tid[r["task"]]["single"] for r in results]
    rng = random.Random(42)
    boots = sorted(sum(deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(5000))
    summary = {
        "single_v2_mean": an["single_v2"]["equal"],
        "old_1turn_judge_mean": round(old_mean, 2),
        "new_2turn_judge_mean": round(new_mean, 2),
        "delta_vs_single_v2": round(new_mean - an["single_v2"]["equal"], 2),
        "bootstrap_95ci_vs_single": [round(boots[125], 2), round(boots[4875], 2)],
        "new_labor_w": round(new_lab, 2),
        "new_price_w": round(new_prc, 2),
        "oracle_max_ab": an["oracle_max_ab"]["equal"],
        "probe_parsed_count": f"{parsed_cnt}/{n}",
        "judge_accuracy_nontie": f"{acc}/{len(nontie)} ({acc/max(1,len(nontie))*100:.1f}%)",
        "wins_ties_losses_vs_single": [
            sum(1 for d in deltas if d > 1e-6),
            sum(1 for d in deltas if abs(d) <= 1e-6),
            sum(1 for d in deltas if d < -1e-6),
        ],
        "adaptive_pareto": pareto,
        "per_task": results,
    }
    (OUT_ROOT / "v21_deepdiff_rejudge_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
