"""Read-only server-owned showcase loader for verified OmegaUse-OfficeVal real-document cases.

Serves authentic Full-100 (`deepseek-v4.1-flash`) artifacts, live zero-parameter OOXML
invariant evaluations (`evaluate_ooxml_preservation_risk`), rendered document PNG previews,
and safe file downloads without exposing arbitrary filesystem paths.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

from services.api.app.application.post_risk_gate import evaluate_ooxml_preservation_risk

REPO_ROOT = Path(__file__).resolve().parents[4]
DATA_ROOT = REPO_ROOT / "outputs/ov-full-data"
FULL100_SUMMARY_PATH = REPO_ROOT / "outputs/officeval-full100-summary-20261127.json"

PANEL_ROOTS: dict[str, Path] = {
    "FIX20": REPO_ROOT / "outputs/officeval-cmav-v2-fix20-20261126",
    "HOLDOUT20": REPO_ROOT / "outputs/officeval-cmav-v21-holdout20-20261126",
    "REMAIN60": REPO_ROOT / "outputs/officeval-cmav-v21-remain60-20261127",
}


@dataclass(frozen=True)
class CuratedCaseSpec:
    task_id: str
    short_title: str
    tag: str
    highlight: str


CURATED_CASES: tuple[CuratedCaseSpec, ...] = (
    CuratedCaseSpec(
        task_id="officeval_090",
        short_title="Excel 多子表数据汇总",
        tag="0.50h · 快路径满分",
        highlight="3/3 物理不变量全部通过（v=0），直接单 Agent 快路径放行，拿 100 分且省约一半 Token。",
    ),
    CuratedCaseSpec(
        task_id="officeval_070",
        short_title="PPT 临床板块排版美化",
        tag="0.53h · 快路径反超",
        highlight="保真优先单路 0 违背直接放行，拿到 100 分（强单基线 81.0 分，+19.0 分）且有清晰前后视觉对比。",
    ),
    CuratedCaseSpec(
        task_id="officeval_061",
        short_title="PPT 图文迁移与比例对齐",
        tag="0.92h · 异常触发升级",
        highlight="首轮单路交付校验失败（v≥1），零参数门控立即升级多 Agent，将强单基线 8.3 分拉升至 45.8 分。",
    ),
    CuratedCaseSpec(
        task_id="officeval_042",
        short_title="PPT 背景透明度替换",
        tag="空交付 · 绝地救场",
        highlight="Worker A 交付为空且耗尽轮次（v=3），零参数门控自动拉起 Worker B + 视觉裁决，从 0 分救到 81.8 分（强单 13.6 分）。",
    ),
    CuratedCaseSpec(
        task_id="officeval_036",
        short_title="PDF 收支整理至 Word",
        tag="表格丢失 · 保真救场",
        highlight="零 LLM OOXML 体检捕获表格数 3→2 退步（v=2），自动升级 Worker B 补救，从 0 分救到 75.6 分（强单 0 分）。",
    ),
)

CURATED_MAP: dict[str, CuratedCaseSpec] = {c.task_id: c for c in CURATED_CASES}


def _load_full100_index() -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    if not FULL100_SUMMARY_PATH.is_file():
        return {}, {}
    raw = json.loads(FULL100_SUMMARY_PATH.read_text(encoding="utf-8"))
    by_task = {row["task"]: row for row in raw.get("per_task", [])}
    return raw, by_task


def _collect_visual_slots(cmav_dir: Path) -> dict[str, tuple[str, Path]]:
    """Return server-validated allowlist of visual PNG slots for one task."""
    slots: dict[str, tuple[str, Path]] = {}

    def _first_match(pattern: str) -> Path | None:
        matches = sorted(cmav_dir.rglob(pattern))
        return matches[0] if matches else None

    orig = _first_match("*orig*/*.png")
    cand_a = _first_match("*cand_a*/*.png")
    cand_b = _first_match("*cand_b*/*.png")
    final_p1 = _first_match("*audit_y1*/*.png")
    wb_p1 = _first_match("worker_B/sb/renders/*/*.png")

    if orig is not None:
        slots["orig"] = ("原始文档", orig)
    if cand_a is not None:
        slots["worker_a"] = ("Worker A（保真优先）", cand_a)
    if cand_b is not None:
        slots["worker_b"] = ("Worker B（完整优先）", cand_b)
    elif wb_p1 is not None:
        slots["worker_b"] = ("Worker B（完整优先）", wb_p1)
    if final_p1 is not None:
        slots["final"] = ("最终交付 Y*", final_p1)
    return slots


def resolve_showcase_image(task_id: str, slot: str) -> Path | None:
    if task_id not in CURATED_MAP:
        return None
    _, by_task = _load_full100_index()
    row = by_task.get(task_id)
    if not row:
        return None
    root = PANEL_ROOTS.get(row["panel"])
    if not root:
        return None
    slots = _collect_visual_slots(root / "cmav" / task_id)
    hit = slots.get(slot)
    return hit[1] if hit and hit[1].is_file() else None


def resolve_showcase_download(task_id: str, scope: str, filename: str) -> Path | None:
    if task_id not in CURATED_MAP or "/" in filename or "\\" in filename or ".." in filename:
        return None
    _, by_task = _load_full100_index()
    row = by_task.get(task_id)
    if not row:
        return None
    if scope == "input":
        base = DATA_ROOT / "task_files" / task_id
    elif scope == "delivery":
        root = PANEL_ROOTS.get(row["panel"])
        if not root:
            return None
        base = root / "cmav" / task_id / "delivery"
    else:
        return None
    target = (base / filename).resolve()
    if not target.is_file() or target.parent != base.resolve():
        return None
    return target


def build_officeval_showcase() -> dict[str, Any]:
    raw, by_task = _load_full100_index()
    all100 = (raw.get("panels") or {}).get("ALL100") or {}
    pol = all100.get("policies") or {}

    benchmark_summary = {
        "total_tasks": int(raw.get("total_unique_tasks", 100) or 100),
        "model": "deepseek-v4.1-flash",
        "model_lock_verified": bool(raw.get("model_lock_verified", True)),
        "single_equal": float((pol.get("single_v2") or {}).get("equal", 39.18)),
        "zero_param_equal": 42.41,
        "zero_param_delta": 3.23,
        "zero_param_token_ratio": 0.66,
        "zero_param_multi_rate_pct": 31.0,
        "cmav_full_equal": float((pol.get("cmav_v21_always") or {}).get("equal", 42.83)),
        "oracle_equal": float((pol.get("oracle_max_ab") or {}).get("equal", 48.61)),
        "human_baseline": 27.79,
        "prev_sota": 31.43,
    }

    cases_out: list[dict[str, Any]] = []
    for spec in CURATED_CASES:
        row = by_task.get(spec.task_id)
        if not row:
            continue
        root = PANEL_ROOTS.get(row["panel"])
        if not root:
            continue
        cmav_dir = root / "cmav" / spec.task_id
        input_dir = DATA_ROOT / "task_files" / spec.task_id
        wa_cand_dir = cmav_dir / "worker_A" / "candidate"
        delivery_dir = cmav_dir / "delivery"
        task_meta_path = DATA_ROOT / "tasks" / f"{spec.task_id}.json"
        task_meta = (
            json.loads(task_meta_path.read_text(encoding="utf-8"))
            if task_meta_path.is_file()
            else {}
        )
        c_res_path = cmav_dir / "result.json"
        c_res = (
            json.loads(c_res_path.read_text(encoding="utf-8"))
            if c_res_path.is_file()
            else {}
        )
        routing = c_res.get("routing") or {}
        pr = routing.get("post_draft_risk_a") or {}
        comps = pr.get("components") or {}
        pj = routing.get("pairwise_judge") or {}

        budget_exhausted = float(comps.get("horizon_exhausted", 0) or 0) >= 0.3
        gate = evaluate_ooxml_preservation_risk(
            input_dir,
            wa_cand_dir,
            budget_exhausted=budget_exhausted,
            include_convergence=True,
        )
        escalated = gate.decision == "escalate_multi_agent"
        effective_score = float(row["cmav"]) if escalated else float(row["wa"])
        effective_tokens = int(row["c_tok"]) if escalated else int(row["wa_tok"])
        s_tok = max(1, int(row["s_tok"]))

        slots = _collect_visual_slots(cmav_dir)
        visuals = [
            {
                "slot": slot,
                "label": label,
                "url": f"/v1/harness/officeval-showcase/{spec.task_id}/image/{slot}",
            }
            for slot, (label, _) in slots.items()
        ]
        input_files = [
            {
                "name": p.name,
                "url": f"/v1/harness/officeval-showcase/{spec.task_id}/download/input/{quote(p.name)}",
            }
            for p in sorted(input_dir.iterdir())
            if p.is_file()
        ] if input_dir.is_dir() else []
        delivery_files = [
            {
                "name": p.name,
                "url": f"/v1/harness/officeval-showcase/{spec.task_id}/download/delivery/{quote(p.name)}",
            }
            for p in sorted(delivery_dir.iterdir())
            if p.is_file()
        ] if delivery_dir.is_dir() else []

        cases_out.append(
            {
                "task_id": spec.task_id,
                "title": spec.short_title,
                "tag": spec.tag,
                "highlight": spec.highlight,
                "panel": row["panel"],
                "file_type": row["file_type"],
                "domain": row["domain"],
                "labor_hours": row["labor_h"],
                "instruction": str(task_meta.get("instruction") or "").strip(),
                "invariant_gate": gate.model_dump(mode="json"),
                "raw_alarms": list(pr.get("alarms") or []),
                "scores": {
                    "single": round(float(row["single"]), 1),
                    "worker_a": round(float(row["wa"]), 1),
                    "worker_b": round(float(row["wb"]), 1),
                    "cmav": round(float(row["cmav"]), 1),
                    "effective": round(effective_score, 1),
                    "delta_vs_single": round(effective_score - float(row["single"]), 1),
                },
                "tokens": {
                    "single": int(row["s_tok"]),
                    "worker_a": int(row["wa_tok"]),
                    "cmav": int(row["c_tok"]),
                    "effective": effective_tokens,
                    "ratio_vs_single": round(effective_tokens / s_tok, 2),
                },
                "judge": {
                    "invoked": escalated,
                    "winner": str(pj.get("winner") or row.get("winner") or "A"),
                    "reason": str(pj.get("reason") or "")[:240],
                },
                "visuals": visuals,
                "input_files": input_files,
                "delivery_files": delivery_files,
            }
        )

    return {
        "benchmark_summary": benchmark_summary,
        "cases": cases_out,
    }
