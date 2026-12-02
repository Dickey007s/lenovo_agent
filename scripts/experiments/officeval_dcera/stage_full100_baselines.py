"""Stage Full-100 classic multi-agent baselines directory & 4 sequential batches of 20 tasks."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
FULL100_SUMMARY = REPO / "outputs" / "officeval-full100-summary-20261127.json"
HOLDOUT20_SRC = REPO / "outputs" / "officeval-baselines-holdout20-20261129"
FULL100_DST = REPO / "outputs" / "officeval-baselines-full100-20261129"
ARMS = ("plan_exec", "actor_critic", "homo_bon")


def _copy_if_valid(src_dir: Path, dst_dir: Path) -> None:
    r_src = src_dir / "result.json"
    g_src = src_dir / "grade.json"
    if not r_src.is_file() or not g_src.is_file():
        raise FileNotFoundError(f"Missing HOLDOUT20 artifact in {src_dir}")
    dst_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(r_src, dst_dir / "result.json")
    shutil.copy2(g_src, dst_dir / "grade.json")
    d_src = src_dir / "delivery"
    d_dst = dst_dir / "delivery"
    if d_dst.exists():
        shutil.rmtree(d_dst)
    if d_src.is_dir():
        shutil.copytree(d_src, d_dst)


def _write_manifest(path: Path, name: str, tasks: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"name": name, "count": len(tasks), "tasks": tasks}, indent=2), encoding="utf-8")


def main() -> None:
    full = json.loads(FULL100_SUMMARY.read_text(encoding="utf-8"))
    per_task = full["per_task"]
    fix20 = sorted(r["task"] for r in per_task if r["panel"] == "FIX20")
    holdout20 = sorted(r["task"] for r in per_task if r["panel"] == "HOLDOUT20")
    remain60 = sorted(r["task"] for r in per_task if r["panel"] == "REMAIN60")
    all100 = sorted(r["task"] for r in per_task)

    assert len(fix20) == 20 and len(holdout20) == 20 and len(remain60) == 60 and len(all100) == 100
    assert len(set(fix20) | set(holdout20) | set(remain60)) == 100

    copied = 0
    for arm in ARMS:
        for tid in holdout20:
            _copy_if_valid(HOLDOUT20_SRC / arm / tid, FULL100_DST / arm / tid)
            copied += 1

    manifests_dir = FULL100_DST / "manifests"
    _write_manifest(manifests_dir / "all100.json", "all100", all100)
    _write_manifest(manifests_dir / "batch1_fix20.json", "batch1_fix20", fix20)
    _write_manifest(manifests_dir / "batch2_remain_a.json", "batch2_remain_a", remain60[0:20])
    _write_manifest(manifests_dir / "batch3_remain_b.json", "batch3_remain_b", remain60[20:40])
    _write_manifest(manifests_dir / "batch4_remain_c.json", "batch4_remain_c", remain60[40:60])

    print(
        f"Staged {FULL100_DST}: seeded {copied} HOLDOUT20 runs; "
        f"wrote 4x20 remaining batch manifests (80 tasks, 240 new runs)."
    )


if __name__ == "__main__":
    main()
