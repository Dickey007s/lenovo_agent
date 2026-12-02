"""Paired Equal-Budget OfficeVal Runner & Black-Box Official Grader for D-CERA."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import random
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]
SCRIPTS_EXP = REPO / "scripts/experiments"
if str(SCRIPTS_EXP) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_EXP))

from officeval_dcera.agents import ArmRunResult, run_dcera_multi, run_same_draft_fork, run_strong_single  # noqa: E402
from officeval_dcera.baselines import run_actor_critic, run_homogeneous_bon, run_plan_and_execute  # noqa: E402
from officeval_dcera.cmav import run_adaptive_cmav, run_cmav_multi  # noqa: E402
from officeval_dcera.llm_client import MultimodalLLMClient, load_llm_config  # noqa: E402
from officeval_dcera.sandbox import DEFAULT_IMAGE, _cleanup_wsl_keepalive  # noqa: E402
from officeval_rg_grade import grade_new  # noqa: E402

DATA = REPO / "outputs/ov-full-data"
UPSTREAM = REPO / "outputs/officeval-full-20261123/upstream"
FIXED20 = [
    "officeval_001", "officeval_008", "officeval_010", "officeval_023", "officeval_026",
    "officeval_028", "officeval_039", "officeval_044", "officeval_047", "officeval_067",
    "officeval_069", "officeval_072", "officeval_073", "officeval_076", "officeval_084",
    "officeval_089", "officeval_091", "officeval_092", "officeval_097", "officeval_099",
]


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def paired_bootstrap_ci(deltas: list[float], n_boot: int = 5000, seed: int = 42) -> tuple[float, float]:
    if not deltas:
        return 0.0, 0.0
    rng = random.Random(seed)
    n = len(deltas)
    means = sorted(sum(deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def run_one(
    task_id: str,
    arm: str,
    out_root: Path,
    budget: int,
    model_override: str | None,
    *,
    thinking_override: str | None = None,
    image: str = DEFAULT_IMAGE,
    pre_threshold: float = 0.60,
    post_threshold: float = 0.35,
) -> dict[str, Any]:
    task = json.loads((DATA / "tasks" / f"{task_id}.json").read_text(encoding="utf-8"))
    input_dir = DATA / "task_files" / task_id
    run_dir = out_root / arm / task_id
    result_path = run_dir / "result.json"
    if result_path.is_file():
        return json.loads(result_path.read_text(encoding="utf-8"))

    cfg = load_llm_config(REPO, model_override=model_override, thinking_override=thinking_override)
    client = MultimodalLLMClient(cfg)
    if arm == "single":
        res: ArmRunResult = run_strong_single(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            client=client,
            max_calls=budget,
            image=image,
        )
    elif arm == "dcera":
        res = run_dcera_multi(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            client=client,
            max_calls=budget,
            image=image,
        )
    elif arm == "cmav":
        res = run_cmav_multi(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            cfg=cfg,
            max_calls=budget,
            image=image,
        )
    elif arm == "adaptive_cmav":
        res = run_adaptive_cmav(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            cfg=cfg,
            max_calls=budget,
            image=image,
            pre_threshold=pre_threshold,
            post_threshold=post_threshold,
        )
    elif arm == "plan_exec":
        res = run_plan_and_execute(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            client=client,
            max_calls=budget,
            image=image,
        )
    elif arm == "actor_critic":
        res = run_actor_critic(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            client=client,
            max_calls=budget,
            image=image,
        )
    elif arm == "homo_bon":
        res = run_homogeneous_bon(
            task_id=task_id,
            instruction=task["instruction"],
            input_dir=input_dir,
            run_dir=run_dir,
            client=client,
            max_calls=budget,
            image=image,
        )
    else:
        raise ValueError(f"Unknown arm: {arm}")

    payload = asdict(res)
    if client.receipts or "receipts" not in payload:
        payload["receipts"] = [asdict(r) for r in client.receipts]
    save_json(result_path, payload)
    print(f"[{arm}] {task_id} status={res.status} calls={res.calls_used}/{budget} files={len(res.files)} tokens={res.total_tokens}", flush=True)
    return payload


def grade_arm(tasks: list[str], arm: str, out_root: Path) -> dict[str, dict[str, Any]]:
    grades: dict[str, dict[str, Any]] = {}
    for task_id in tasks:
        folder = out_root / arm / task_id
        grade_path = folder / "grade.json"
        if grade_path.is_file():
            grades[task_id] = json.loads(grade_path.read_text(encoding="utf-8"))
            continue
        res = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        g = grade_new(task_id, res, folder, UPSTREAM)
        save_json(grade_path, g)
        grades[task_id] = g
        norm = None if g.get("normalized") is None else round(g["normalized"] * 100, 2)
        print(f"[GRADE {arm}] {task_id} -> {norm} {g.get('grade_error', '')}", flush=True)
    return grades


def build_summary(tasks: list[str], out_root: Path, arms: list[str]) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tasks": tasks,
        "arms": {},
        "paired": None,
    }
    by_arm: dict[str, dict[str, float | None]] = {}
    for arm in arms:
        scores: dict[str, float | None] = {}
        calls = 0
        tokens = 0
        submitted = 0
        adopted_patches = 0
        rollbacks = 0
        for tid in tasks:
            folder = out_root / arm / tid
            r = json.loads((folder / "result.json").read_text(encoding="utf-8"))
            g = json.loads((folder / "grade.json").read_text(encoding="utf-8"))
            scores[tid] = None if g.get("normalized") is None else float(g["normalized"]) * 100.0
            calls += int(r.get("calls_used", 0))
            tokens += int(r.get("total_tokens", 0))
            if r.get("status") == "submitted":
                submitted += 1
            gd = r.get("gate_decision")
            if isinstance(gd, dict):
                if gd.get("adopted_refined"):
                    adopted_patches += 1
                else:
                    rollbacks += 1
        valid = [v for v in scores.values() if v is not None]
        by_arm[arm] = scores
        summary["arms"][arm] = {
            "valid_count": len(valid),
            "mean_score": round(sum(valid) / len(valid), 2) if valid else 0.0,
            "submitted_count": submitted,
            "total_calls": calls,
            "total_tokens": tokens,
            "gate_adopted_patches": adopted_patches,
            "gate_rollbacks": rollbacks,
            "scores": {k: (None if v is None else round(v, 2)) for k, v in scores.items()},
        }

    pair_keys = (
        ("single", "adaptive_cmav") if ("single" in by_arm and "adaptive_cmav" in by_arm)
        else ("single", "cmav") if ("single" in by_arm and "cmav" in by_arm)
        else ("single", "dcera") if ("single" in by_arm and "dcera" in by_arm)
        else ("fork_single", "fork_dcera") if ("fork_single" in by_arm and "fork_dcera" in by_arm)
        else None
    )
    if pair_keys is not None:
        a_key, b_key = pair_keys
        common = [t for t in tasks if by_arm[a_key].get(t) is not None and by_arm[b_key].get(t) is not None]
        deltas = [by_arm[b_key][t] - by_arm[a_key][t] for t in common]  # type: ignore[operator]
        ci_lo, ci_hi = paired_bootstrap_ci(deltas)
        wins = sum(1 for d in deltas if d > 1e-6)
        losses = sum(1 for d in deltas if d < -1e-6)
        ties = len(deltas) - wins - losses
        summary["paired"] = {
            "baseline_arm": a_key,
            "treatment_arm": b_key,
            "common_tasks": len(common),
            "single_mean": round(sum(by_arm[a_key][t] for t in common) / len(common), 2) if common else 0.0,  # type: ignore[misc]
            "dcera_mean": round(sum(by_arm[b_key][t] for t in common) / len(common), 2) if common else 0.0,  # type: ignore[misc]
            "mean_delta": round(sum(deltas) / len(deltas), 2) if deltas else 0.0,
            "bootstrap_95ci": [round(ci_lo, 2), round(ci_hi, 2)],
            "wins": wins,
            "ties": ties,
            "losses": losses,
        }
    save_json(out_root / "summary.json", summary)
    return summary


def run_fork_one(task_id: str, out_root: Path, draft_budget: int, post_budget: int, model_override: str | None) -> None:
    s_path = out_root / "fork_single" / task_id / "result.json"
    m_path = out_root / "fork_dcera" / task_id / "result.json"
    if s_path.is_file() and m_path.is_file():
        return
    task = json.loads((DATA / "tasks" / f"{task_id}.json").read_text(encoding="utf-8"))
    input_dir = DATA / "task_files" / task_id
    cfg = load_llm_config(REPO, model_override=model_override)
    fork_root = out_root / "_forks" / task_id
    res_s, res_m = run_same_draft_fork(
        task_id=task_id,
        instruction=task["instruction"],
        input_dir=input_dir,
        fork_root=fork_root,
        cfg=cfg,
        draft_budget=draft_budget,
        post_budget=post_budget,
    )
    # Copy deliveries into standard arm/task_id/delivery layout for uniform grading
    import shutil
    for arm_name, res_obj, src_sub in (
        ("fork_single", res_s, fork_root / "fork_single" / "delivery"),
        ("fork_dcera", res_m, fork_root / "fork_dcera" / "delivery"),
    ):
        dest_dir = out_root / arm_name / task_id / "delivery"
        if dest_dir.exists():
            shutil.rmtree(dest_dir)
        shutil.copytree(src_sub, dest_dir)
        save_json(out_root / arm_name / task_id / "result.json", asdict(res_obj))
    print(
        f"[FORK] {task_id} single(calls={res_s.calls_used},tok={res_s.total_tokens},files={len(res_s.files)}) "
        f"vs dcera(calls={res_m.calls_used},tok={res_m.total_tokens},files={len(res_m.files)},gate={(res_m.gate_decision or {}).get('reason','-')})",
        flush=True,
    )


def main() -> None:
    p = argparse.ArgumentParser(description="Run equal-budget paired Single vs C-MAV v2 on OfficeVal.")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--tasks", nargs="+", default=FIXED20)
    p.add_argument("--tasks-file", type=Path, default=None, help="Optional JSON manifest with a 'tasks' list.")
    p.add_argument(
        "--arms",
        nargs="+",
        choices=["single", "dcera", "cmav", "adaptive_cmav", "fork", "plan_exec", "actor_critic", "homo_bon"],
        default=["single", "cmav"],
    )
    p.add_argument("--budget", type=int, default=18)
    p.add_argument("--single-budget", type=int, default=None, help="Optional separate call budget for single arm (for equal-token-cost runs).")
    p.add_argument("--draft-budget", type=int, default=7)
    p.add_argument("--post-budget", type=int, default=3)
    p.add_argument("--concurrency", type=int, default=2)
    p.add_argument("--model", default=None)
    p.add_argument("--thinking", choices=["enabled", "disabled"], default=None)
    p.add_argument("--image", default=DEFAULT_IMAGE)
    p.add_argument("--pre-threshold", type=float, default=0.60)
    p.add_argument("--post-threshold", type=float, default=0.35)
    p.add_argument("--grade", action="store_true")
    args = p.parse_args()

    raw_tasks = args.tasks
    if args.tasks_file is not None:
        manifest = json.loads(args.tasks_file.read_text(encoding="utf-8"))
        raw_tasks = manifest["tasks"] if isinstance(manifest, dict) else list(manifest)
    tasks = [t if t.startswith("officeval_") else f"officeval_{int(t):03d}" for t in raw_tasks]
    args.out.mkdir(parents=True, exist_ok=True)
    cfg_check = load_llm_config(REPO, model_override=args.model, thinking_override=args.thinking)
    print(
        f"[CONFIG] model={cfg_check.model} thinking={cfg_check.thinking_mode} image={args.image} "
        f"arms={args.arms} tasks={len(tasks)} single_budget={args.single_budget or args.budget} "
        f"budget={args.budget} concurrency={args.concurrency}",
        flush=True,
    )

    if "fork" in args.arms:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futs = [pool.submit(run_fork_one, tid, args.out, args.draft_budget, args.post_budget, args.model) for tid in tasks]
            for f in futs:
                f.result()
        eval_arms = ["fork_single", "fork_dcera"]
    else:
        jobs = [(tid, arm) for tid in tasks for arm in args.arms]
        failures: list[tuple[str, str, str]] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            fut_map = {
                pool.submit(
                    run_one,
                    tid,
                    arm,
                    args.out,
                    (args.single_budget if (arm == "single" and args.single_budget is not None) else args.budget),
                    args.model,
                    thinking_override=args.thinking,
                    image=args.image,
                    pre_threshold=args.pre_threshold,
                    post_threshold=args.post_threshold,
                ): (tid, arm)
                for tid, arm in jobs
            }
            for f in concurrent.futures.as_completed(fut_map):
                tid, arm = fut_map[f]
                try:
                    f.result()
                except Exception as exc:  # noqa: BLE001
                    failures.append((tid, arm, f"{type(exc).__name__}: {exc}"))
                    print(f"[ERROR {arm}] {tid}: {type(exc).__name__}: {exc}", flush=True)
        if failures:
            print(f"[WARN] {len(failures)} job(s) failed and will be skipped in grading: {failures[:10]}", flush=True)
        eval_arms = list(args.arms)

    _cleanup_wsl_keepalive()

    if args.grade:
        for arm in eval_arms:
            ready_tasks = [t for t in tasks if (args.out / arm / t / "result.json").is_file()]
            grade_arm(ready_tasks, arm, args.out)
        ready_all = [t for t in tasks if all((args.out / arm / t / "grade.json").is_file() for arm in eval_arms)]
        summary = build_summary(ready_all, args.out, eval_arms)
        print(json.dumps(summary["paired"] or summary["arms"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
