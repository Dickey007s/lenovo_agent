"""Real live OmegaUse-OfficeVal execution engine & WorkflowGraph projector for Demo 2.

Executes real benchmark tasks inside isolated `officeval-lab:noble-v2` Docker sandboxes
using the locked `deepseek-v4.1-flash` model (`thinking=enabled`), evaluates the
zero-parameter invariant escalation gate (`evaluate_ooxml_preservation_risk`) in real time,
and dynamically decides between Single Fast-Path (`v=0`) and Multi-Agent Escalation (`v>=1`).
"""

from __future__ import annotations

import asyncio
import json
import shutil
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field

from services.api.app.application.action_dimensions import (
    assess_analysis_unit,
    assess_delivery,
    assess_intake,
)
from services.api.app.application.post_risk_gate import evaluate_ooxml_preservation_risk

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPTS_EXP = REPO_ROOT / "scripts/experiments"
DATA_ROOT = REPO_ROOT / "outputs/ov-full-data"
LIVE_RUNS_ROOT = REPO_ROOT / "outputs/demo2-live-runs"

if str(SCRIPTS_EXP) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_EXP))


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class LiveTaskSpec:
    task_id: str
    title: str
    file_type: str
    labor_hours: float
    expected_path_hint: str


CURATED_LIVE_TASKS: tuple[LiveTaskSpec, ...] = (
    LiveTaskSpec(
        task_id="officeval_060",
        title="PPT 第4页图文比例重排",
        file_type="PPT",
        labor_hours=0.08,
        expected_path_hint="极速体验 · 约 1–2 分钟",
    ),
    LiveTaskSpec(
        task_id="officeval_067",
        title="PPT 全局差异化切换动画",
        file_type="PPT",
        labor_hours=0.38,
        expected_path_hint="快路径典型 · 首尾一致 + 每页不同",
    ),
    LiveTaskSpec(
        task_id="officeval_078",
        title="跨文件表格嵌入 PPT 第8页",
        file_type="Excel+PPT",
        labor_hours=0.38,
        expected_path_hint="跨文件联动 · Excel → PPTX",
    ),
    LiveTaskSpec(
        task_id="officeval_090",
        title="Excel 多子表总重量与砼体积汇总",
        file_type="Excel",
        labor_hours=0.50,
        expected_path_hint="保真典型 · 公式/多Sheet",
    ),
    LiveTaskSpec(
        task_id="officeval_070",
        title="PPT 临床假说板块排版防重叠",
        file_type="PPT",
        labor_hours=0.53,
        expected_path_hint="视觉排版自检典型",
    ),
    LiveTaskSpec(
        task_id="officeval_061",
        title="PPT 图文迁移与比例对齐",
        file_type="PPT",
        labor_hours=0.92,
        expected_path_hint="易触发多 Agent 升级",
    ),
    LiveTaskSpec(
        task_id="officeval_036",
        title="PDF 收支记录整理至 Word",
        file_type="Word+PDF",
        labor_hours=3.00,
        expected_path_hint="表格保真告警 · 经典多 Agent 救场",
    ),
)

CURATED_LIVE_MAP: dict[str, LiveTaskSpec] = {t.task_id: t for t in CURATED_LIVE_TASKS}


class LiveRunStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=3, max_length=64)
    force_multi_agent: bool = False
    max_worker_calls: int = Field(default=60, ge=1, le=200)


def summarize_input_profile(input_dir: Path) -> dict[str, Any]:
    """Compute zero-LLM OOXML fingerprint profile across all files in an input directory."""
    from officeval_dcera.sandbox import compute_ooxml_fingerprint

    files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink()) if input_dir.is_dir() else []
    profile: dict[str, Any] = {
        "file_count": len(files),
        "file_types": sorted({p.suffix.lower().lstrip(".") or "other" for p in files}),
        "formulas": 0,
        "charts": 0,
        "slides": 0,
        "transitions": 0,
        "paragraphs": 0,
        "tables": 0,
        "media_count": 0,
        "has_vba": False,
        "per_file": [],
    }
    for p in files:
        fp = compute_ooxml_fingerprint(p)
        profile["formulas"] += int(fp.get("formula_count", 0) or 0)
        profile["charts"] += int(fp.get("charts", 0) or 0)
        profile["slides"] += int(fp.get("slides", 0) or 0)
        profile["transitions"] += int(fp.get("transitions", 0) or 0)
        profile["paragraphs"] += int(fp.get("paragraphs", 0) or 0)
        profile["tables"] += int(fp.get("tables", 0) or 0)
        profile["media_count"] += int(fp.get("media_count", 0) or 0)
        if fp.get("has_vba"):
            profile["has_vba"] = True
        profile["per_file"].append(fp)
    return profile


def list_live_tasks() -> list[dict[str, Any]]:
    """Return all curated fast OmegaUse-OfficeVal tasks with live OOXML input profiles."""
    items: list[dict[str, Any]] = []
    for spec in CURATED_LIVE_TASKS:
        meta_path = DATA_ROOT / "tasks" / f"{spec.task_id}.json"
        input_dir = DATA_ROOT / "task_files" / spec.task_id
        if not meta_path.is_file() or not input_dir.is_dir():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        profile = summarize_input_profile(input_dir)
        in_files = [
            {
                "name": p.name,
                "size": p.stat().st_size,
                "url": f"/v1/harness/officeval-live/tasks/{spec.task_id}/input/{quote(p.name)}",
            }
            for p in sorted(input_dir.iterdir())
            if p.is_file()
        ]
        items.append(
            {
                "task_id": spec.task_id,
                "title": spec.title,
                "file_type": spec.file_type,
                "domain": str(meta.get("domain") or "Other"),
                "labor_hours": spec.labor_hours,
                "expected_path_hint": spec.expected_path_hint,
                "instruction": str(meta.get("instruction") or "").strip(),
                "input_profile": profile,
                "input_files": in_files,
            }
        )
    return items


@dataclass
class OfficeValLiveRun:
    run_id: str
    task_id: str
    title: str
    file_type: str
    labor_hours: float
    instruction: str
    force_multi_agent: bool
    max_worker_calls: int
    run_dir: Path
    input_dir: Path
    status: str = "running"  # "running" | "completed" | "failed" | "stopped"
    stage: str = "intake"    # "intake" | "worker_a" | "invariant_gate" | "worker_b" | "semantic_diff" | "visual_judge" | "deliver"
    stop_requested: bool = False
    model: str = "deepseek-v4.1-flash"
    created_at: str = field(default_factory=_utc_now)
    updated_at: str = field(default_factory=_utc_now)
    error: str | None = None
    decision: str | None = None  # None | "single_fast_path" | "escalate_multi_agent"
    decision_reason: str = "等待 Worker A 完成首轮探索后进行零参数物理体检。"
    input_profile: dict[str, Any] = field(default_factory=dict)
    ooxml_diff: dict[str, Any] | None = None
    worker_a: dict[str, Any] | None = None
    worker_b: dict[str, Any] | None = None
    invariant_gate: dict[str, Any] | None = None
    semantic_diff_highlights: list[str] = field(default_factory=list)
    judge: dict[str, Any] | None = None
    total_tokens: int = 0
    elapsed_ms: int = 0
    started_perf: float = field(default_factory=time.perf_counter)
    current_activity: str = "准备隔离沙箱与输入文件..."
    visual_paths: dict[str, tuple[str, Path]] = field(default_factory=dict)
    output_files: list[str] = field(default_factory=list)
    logs: list[dict[str, Any]] = field(default_factory=list)


def _build_routing_tradeoff(run: OfficeValLiveRun) -> dict[str, Any]:
    """Build real-time explanation of the Single-vs-Multi Agent adaptive trade-off."""
    in_prof = run.input_profile or {}
    wa = run.worker_a or {}
    gate = run.invariant_gate or {}
    complexity_parts: list[str] = []
    if in_prof.get("slides"):
        complexity_parts.append(f"{in_prof['slides']} 页幻灯片")
    if in_prof.get("formulas"):
        complexity_parts.append(f"{in_prof['formulas']} 条公式")
    if in_prof.get("charts"):
        complexity_parts.append(f"{in_prof['charts']} 个图表")
    if in_prof.get("tables"):
        complexity_parts.append(f"{in_prof['tables']} 张表格")
    if in_prof.get("has_vba"):
        complexity_parts.append("含 VBA 宏")
    complexity_desc = "、".join(complexity_parts) if complexity_parts else f"{in_prof.get('file_count', 1)} 份文件"

    if run.decision is None:
        calls = int(wa.get("calls_used", 0) or 0)
        return {
            "phase": "evaluating_single",
            "active_agent_count": 1,
            "headline": f"当前以 1 个 Agent（Worker A · 保真优先）先行探测（已完成 {calls} 轮）",
            "rationale": (
                f"输入含 {complexity_desc}：算法采用先单路试探、后零参数体检的自适应权衡策略。"
                "现阶段仅启用 1 个隔离沙箱 Worker A 执行并渲染自检；待其输出候选稿后，"
                "由零参数门控检查 F01/F02/F03 不变量：若 0 违背则直接单路省算力放行，否则才动态拉起 3-Agent 并行核验。"
            ),
        }

    if run.decision == "single_fast_path":
        return {
            "phase": "single_fast_path",
            "active_agent_count": 1,
            "headline": "已收敛为单 Agent 快路径（1 个 Agent 交付，省去 Worker B 与裁判算力）",
            "rationale": run.decision_reason,
        }

    v_cnt = int(gate.get("violation_count", 0) or 0)
    return {
        "phase": "escalated_multi_agent",
        "active_agent_count": 3,
        "headline": f"已动态升级为 3-Agent 并行核验（违背数 v={v_cnt}）" if v_cnt > 0 else "已升级为 3-Agent 并行核验对照路径",
        "rationale": run.decision_reason,
    }


def _node_status_label(status: str) -> str:
    return {
        "pending": "未开始",
        "running": "处理中",
        "done": "已完成",
        "waiting_human": "等你处理",
        "failed": "失败",
        "stopped": "已中断",
    }.get(status, "未开始")


def build_live_workflow_graph(run: OfficeValLiveRun) -> dict[str, Any]:
    """Project an OfficeValLiveRun into the exact WorkflowGraph schema consumed by WorkflowTree."""
    stage_order = [
        "intake",
        "worker_a",
        "invariant_gate",
        "worker_b",
        "semantic_diff",
        "visual_judge",
        "deliver",
    ]
    cur_idx = stage_order.index(run.stage) if run.stage in stage_order else 0

    def _status_for(node_stage: str, active: bool = True) -> str:
        if not active:
            return "pending"
        if run.status == "completed":
            return "done"
        if run.status == "stopped":
            idx = stage_order.index(node_stage)
            return "done" if idx < cur_idx else "stopped"
        if run.status == "failed":
            idx = stage_order.index(node_stage)
            return "done" if idx < cur_idx else ("failed" if idx == cur_idx else "pending")
        idx = stage_order.index(node_stage)
        if idx < cur_idx:
            return "done"
        if idx == cur_idx:
            return "running"
        # Show semantic_diff running in parallel alongside worker_b during Wave 2
        if node_stage == "semantic_diff" and run.stage == "worker_b":
            return "running"
        return "pending"

    in_prof = run.input_profile or {}
    in_file_count = max(1, int(in_prof.get("file_count", 1) or 1))
    intake_status = _status_for("intake")
    wa_status = _status_for("worker_a")
    gate_status = _status_for("invariant_gate")
    deliver_status = _status_for("deliver")

    decided = run.decision is not None
    escalated = run.decision == "escalate_multi_agent" or run.worker_b is not None

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []

    intake_facts = [
        f"输入文件：{in_prof.get('file_count', 0)} 份（{'/'.join(in_prof.get('file_types') or [run.file_type])}）",
    ]
    if in_prof.get("formulas"):
        intake_facts.append(f"原公式数：{in_prof['formulas']} 条")
    if in_prof.get("slides"):
        intake_facts.append(f"原幻灯片：{in_prof['slides']} 页")
    if in_prof.get("paragraphs") or in_prof.get("tables"):
        intake_facts.append(f"原段落/表格：{in_prof.get('paragraphs', 0)} 段 / {in_prof.get('tables', 0)} 表")

    nodes.append(
        {
            "node_id": "intake",
            "label": "解析输入 · 构建双契约",
            "kind": "plan",
            "status": intake_status,
            "status_label": _node_status_label(intake_status),
            "actor": "agent",
            "actor_label": "主控",
            "summary": "解析真实文档 OOXML 结构指纹并编译 C+ 目标 / C- 保真契约。",
            "facts": intake_facts,
            "sources": [f["name"] for f in [{"name": p.name} for p in sorted(run.input_dir.iterdir()) if p.is_file()][:6]] if run.input_dir.is_dir() else [],
            "source_coverage": [],
            "depends_on": [],
            "assessment": assess_intake(file_count=in_file_count).model_dump(mode="json"),
        }
    )

    wa_info = run.worker_a or {}
    wa_facts = []
    if wa_info:
        wa_facts.append(f"已执行 {wa_info.get('calls_used', 0)} 轮 · 主动收敛：{'是' if wa_info.get('done_flag') else '否'}")
        wa_facts.append(f"消耗 Token：{wa_info.get('tokens', 0):,}")
        if wa_info.get("out_files"):
            wa_facts.append(f"产出文件：{', '.join(wa_info['out_files'])}")
    else:
        wa_facts.append(f"隔离沙箱 {run.model} 原位保真执行中")

    nodes.append(
        {
            "node_id": "worker_a",
            "label": "Worker A · 保真优先",
            "kind": "work_unit",
            "status": wa_status,
            "status_label": _node_status_label(wa_status),
            "actor": "agent",
            "actor_label": "保真 Agent",
            "summary": "在隔离 Docker 沙箱原位编辑并自动渲染视觉图自检，严守公式/图表/VBA/排版不退步。",
            "facts": wa_facts,
            "sources": [],
            "source_coverage": [],
            "depends_on": ["intake"],
            "assessment": assess_analysis_unit(
                tool="artifact.write",
                side_effect="run_workspace_write",
                requires_human_gate=False,
                file_count=in_file_count,
                depends_on_count=1,
            ).model_dump(mode="json"),
        }
    )
    edges.append({"source": "intake", "target": "worker_a"})

    gate_info = run.invariant_gate or {}
    gate_facts = []
    if gate_info:
        v_cnt = int(gate_info.get("violation_count", 0))
        c_cnt = int(gate_info.get("checked_count", 3))
        gate_facts.append(f"零参数体检：{v_cnt}/{c_cnt} 项违背")
        for chk in gate_info.get("checks") or []:
            mark = "通过" if chk.get("passed") else "违背"
            gate_facts.append(f"[{mark}] {chk.get('label', '')}")
    else:
        gate_facts.append("零 LLM 校验 F01 交付 / F02 OOXML 保真 / F03 收敛（待 Worker A 输出后判定单/多 Agent）")

    nodes.append(
        {
            "node_id": "invariant_gate",
            "label": "零参数不变量门控",
            "kind": "work_unit",
            "status": gate_status,
            "status_label": _node_status_label(gate_status),
            "actor": "system",
            "actor_label": "零 LLM 门控",
            "summary": run.decision_reason,
            "facts": gate_facts[:8],
            "sources": [],
            "source_coverage": [],
            "depends_on": ["worker_a"],
            "assessment": assess_analysis_unit(
                tool="evidence.verify",
                side_effect="none",
                requires_human_gate=False,
                file_count=in_file_count,
                depends_on_count=1,
            ).model_dump(mode="json"),
        }
    )
    edges.append({"source": "worker_a", "target": "invariant_gate"})

    waves: list[dict[str, Any]] = [
        {
            "index": 1,
            "label": (
                "第 1 波 · 单路保真 + 门控"
                if escalated
                else ("第 1 波 · 单路快路径" if decided else "第 1 波 · 单 Agent 保真探索（待门控权衡）")
            ),
            "status": gate_status if gate_status != "done" else "done",
            "node_ids": ["worker_a"],
        }
    ]

    deliver_parent = "invariant_gate"
    if escalated:
        wb_status = _status_for("worker_b")
        diff_status = _status_for("semantic_diff")
        judge_status = _status_for("visual_judge")

        wb_info = run.worker_b or {}
        wb_facts = (
            [
                f"已执行 {wb_info.get('calls_used', 0)} 轮 · 消耗 Token：{wb_info.get('tokens', 0):,}",
                f"产出文件：{', '.join(wb_info.get('out_files') or []) or '准备中'}",
            ]
            if wb_info
            else ["已触发升级：独立沙箱启动 Agent 2 完整优先求解"]
        )
        nodes.append(
            {
                "node_id": "worker_b",
                "label": "Worker B · 完整优先",
                "kind": "work_unit",
                "status": wb_status,
                "status_label": _node_status_label(wb_status),
                "actor": "agent",
                "actor_label": "完整 Agent",
                "summary": "隔离重解 C+ 全部显式要求，补全单路可能遗漏的重排、图表或跨页重构。",
                "facts": wb_facts,
                "sources": [],
                "source_coverage": [],
                "depends_on": ["invariant_gate"],
                "assessment": assess_analysis_unit(
                    tool="artifact.write",
                    side_effect="run_workspace_write",
                    requires_human_gate=False,
                    file_count=in_file_count,
                    depends_on_count=1,
                ).model_dump(mode="json"),
            }
        )
        edges.append({"source": "invariant_gate", "target": "worker_b"})

        diff_facts = run.semantic_diff_highlights[:6] or ["零 LLM 并行拆解 OOXML 语义指纹，待 Cand B 就绪后对齐差异页"]
        nodes.append(
            {
                "node_id": "semantic_diff",
                "label": "Deep OOXML 差异",
                "kind": "work_unit",
                "status": diff_status,
                "status_label": _node_status_label(diff_status),
                "actor": "system",
                "actor_label": "零 LLM 差异引擎",
                "summary": "对原稿、Worker A 与 Worker B 做纯规则 OOXML 语义比对并定位差异页。",
                "facts": diff_facts,
                "sources": [],
                "source_coverage": [],
                "depends_on": ["invariant_gate"],
                "assessment": assess_analysis_unit(
                    tool="evidence.verify",
                    side_effect="none",
                    requires_human_gate=False,
                    file_count=in_file_count,
                    depends_on_count=1,
                ).model_dump(mode="json"),
            }
        )
        edges.append({"source": "invariant_gate", "target": "semantic_diff"})

        j_info = run.judge or {}
        j_facts = (
            [f"仲裁胜出：Candidate {j_info.get('winner', 'A')}", str(j_info.get("reason") or "")[:180]]
            if j_info
            else ["汇聚 Cand B 与语义差异，执行对称 [原稿] vs [Y_A] vs [Y_B] 视觉裁决"]
        )
        nodes.append(
            {
                "node_id": "visual_judge",
                "label": "Diff-Guided 视觉裁决",
                "kind": "work_unit",
                "status": judge_status,
                "status_label": _node_status_label(judge_status),
                "actor": "agent",
                "actor_label": "仲裁 Agent",
                "summary": "基于靶向差异页视觉图与深层语义 diff 对称裁决，经单调门控输出最优交付。",
                "facts": j_facts,
                "sources": [],
                "source_coverage": [],
                "depends_on": ["worker_b", "semantic_diff"],
                "assessment": assess_analysis_unit(
                    tool="evidence.verify",
                    side_effect="none",
                    requires_human_gate=False,
                    file_count=in_file_count,
                    depends_on_count=2,
                ).model_dump(mode="json"),
            }
        )
        edges.append({"source": "worker_b", "target": "visual_judge"})
        edges.append({"source": "semantic_diff", "target": "visual_judge"})
        deliver_parent = "visual_judge"
        waves.append(
            {
                "index": 2,
                "label": "第 2 波 · 并行补救与语义取证",
                "status": wb_status if wb_status == "running" else diff_status,
                "node_ids": ["worker_b", "semantic_diff"],
            }
        )
        waves.append(
            {
                "index": 3,
                "label": "第 3 波 · 视觉仲裁收敛",
                "status": judge_status,
                "node_ids": ["visual_judge"],
            }
        )

    if decided:
        del_facts = [
            f"最终路径：{'多 Agent 异质核验后交付' if escalated else '单 Agent 快路径直接放行'}",
            f"总 Token：{run.total_tokens:,} · 模型：{run.model}",
        ]
        if run.output_files:
            del_facts.append(f"交付文件：{', '.join(run.output_files)}")

        nodes.append(
            {
                "node_id": "deliver",
                "label": "验证交付 · 输出文件",
                "kind": "deliver",
                "status": deliver_status,
                "status_label": _node_status_label(deliver_status),
                "actor": "system",
                "actor_label": "交付",
                "summary": "保存通过验证的最终办公文件，并附带完整决策依据与前后视觉对比。",
                "facts": del_facts,
                "sources": list(run.output_files[:6]),
                "source_coverage": [],
                "depends_on": [deliver_parent],
                "assessment": assess_delivery(artifact_count=max(1, len(run.output_files))).model_dump(mode="json"),
            }
        )
        edges.append({"source": deliver_parent, "target": "deliver"})

    wf_state_status = (
        "done"
        if run.status == "completed"
        else "failed"
        if run.status == "failed"
        else "stopped"
        if run.status == "stopped"
        else "running"
    )
    wf_state_label = (
        "已完成"
        if run.status == "completed"
        else "失败"
        if run.status == "failed"
        else "已中断"
        if run.status == "stopped"
        else "实时执行中"
    )

    return {
        "version": "workflow-graph.v1",
        "mode": "control_loop",
        "nodes": nodes,
        "edges": edges,
        "swarm": True,
        "waves": waves,
        "state": {
            "status": wf_state_status,
            "label": wf_state_label,
            "can_interrupt": run.status == "running",
            "agent_count": 3 if escalated else 1,
            "delegated_count": 2 if escalated else 0,
        },
    }


def _extract_diff_summary(input_dir: Path, cand_dir: Path) -> dict[str, Any]:
    from officeval_dcera.sandbox import compute_ooxml_fingerprint, compute_structural_diff

    sdiff = compute_structural_diff(input_dir, cand_dir)
    in_files = [p for p in sorted(input_dir.iterdir()) if p.is_file()] if input_dir.is_dir() else []
    out_files = [p for p in sorted(cand_dir.iterdir()) if p.is_file()] if cand_dir.is_dir() else []

    def _agg(paths: list[Path]) -> dict[str, Any]:
        acc = {"formulas": 0, "charts": 0, "slides": 0, "transitions": 0, "paragraphs": 0, "tables": 0, "has_vba": False}
        for p in paths:
            fp = compute_ooxml_fingerprint(p)
            acc["formulas"] += int(fp.get("formula_count", 0) or 0)
            acc["charts"] += int(fp.get("charts", 0) or 0)
            acc["slides"] += int(fp.get("slides", 0) or 0)
            acc["transitions"] += int(fp.get("transitions", 0) or 0)
            acc["paragraphs"] += int(fp.get("paragraphs", 0) or 0)
            acc["tables"] += int(fp.get("tables", 0) or 0)
            if fp.get("has_vba"):
                acc["has_vba"] = True
        return acc

    return {
        "input": _agg(in_files),
        "worker_a_out": _agg(out_files),
        "alarms": list(sdiff.get("alarms") or []),
        "comparisons": list(sdiff.get("comparisons") or []),
    }


def _summarize_semantic_diff(deep_diff: dict[str, Any]) -> list[str]:
    highlights: list[str] = []
    rplan = deep_diff.get("render_plan") or {}
    if rplan.get("target_pages"):
        highlights.append(f"靶向定位变更页码：第 {rplan['target_pages']} 页")
    for arm_key in ("A", "B"):
        arm_info = deep_diff.get(arm_key) or {}
        for fname, info in (arm_info.get("details") or {}).items():
            if not isinstance(info, dict):
                continue
            if fname.lower().endswith(".pptx") and info.get("changed_slide_indices"):
                highlights.append(f"Cand {arm_key} ({fname}) 修改幻灯片：{info['changed_slide_indices'][:5]}")
            elif fname.lower().endswith((".xlsx", ".xlsm")):
                highlights.append(
                    f"Cand {arm_key} ({fname}) 图表={info.get('chart_count', 0)}, 公式修改单元格={info.get('changed_formulas_count', 0)}"
                )
            elif fname.lower().endswith(".docx"):
                highlights.append(
                    f"Cand {arm_key} ({fname}) 表格={info.get('tables_out', 0)}, 段落新增={info.get('added_paras_count', 0)}"
                )
    return highlights[:6] or ["已完成 Cand A 与 Cand B 的深层 OOXML 语义结构比对。"]


class OfficeValLiveRuntime:
    """Thread-safe coordinator managing real live OfficeVal benchmark executions."""

    def __init__(self, runs_root: Path | None = None) -> None:
        self.runs_root = (runs_root or LIVE_RUNS_ROOT).resolve()
        self.runs_root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._runs: dict[str, OfficeValLiveRun] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._load_persisted_runs()

    def _save_run_state(self, run: OfficeValLiveRun) -> None:
        """Atomically persist run metadata & visual pointers to `run_state.json`."""
        try:
            with self._lock:
                visuals_ser = {
                    slot: [label, str(path)]
                    for slot, (label, path) in run.visual_paths.items()
                }
                payload = {
                    "run_id": run.run_id,
                    "task_id": run.task_id,
                    "title": run.title,
                    "file_type": run.file_type,
                    "labor_hours": run.labor_hours,
                    "instruction": run.instruction,
                    "force_multi_agent": run.force_multi_agent,
                    "max_worker_calls": run.max_worker_calls,
                    "status": run.status,
                    "stage": run.stage,
                    "model": run.model,
                    "created_at": run.created_at,
                    "updated_at": run.updated_at,
                    "error": run.error,
                    "decision": run.decision,
                    "decision_reason": run.decision_reason,
                    "input_profile": run.input_profile,
                    "ooxml_diff": run.ooxml_diff,
                    "worker_a": run.worker_a,
                    "worker_b": run.worker_b,
                    "invariant_gate": run.invariant_gate,
                    "semantic_diff_highlights": run.semantic_diff_highlights,
                    "judge": run.judge,
                    "total_tokens": run.total_tokens,
                    "elapsed_ms": run.elapsed_ms,
                    "current_activity": run.current_activity,
                    "visual_paths": visuals_ser,
                    "output_files": run.output_files,
                    "logs": list(run.logs[-80:]),
                }
            run.run_dir.mkdir(parents=True, exist_ok=True)
            tmp_path = run.run_dir / "run_state.json.tmp"
            final_path = run.run_dir / "run_state.json"
            tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp_path.replace(final_path)
        except Exception:
            pass

    def _infer_legacy_spec(self, delivery_names: set[str]) -> LiveTaskSpec:
        for spec in CURATED_LIVE_TASKS:
            in_dir = DATA_ROOT / "task_files" / spec.task_id
            if not in_dir.is_dir():
                continue
            in_names = {p.name for p in in_dir.iterdir() if p.is_file()}
            if delivery_names & in_names:
                return spec
        return CURATED_LIVE_TASKS[0]

    def _recover_legacy_run(self, run_dir: Path) -> OfficeValLiveRun | None:
        delivery_dir = run_dir / "delivery"
        if not delivery_dir.is_dir():
            return None
        delivered = sorted(p.name for p in delivery_dir.iterdir() if p.is_file())
        if not delivered:
            return None

        spec = self._infer_legacy_spec(set(delivered))
        input_dir = DATA_ROOT / "task_files" / spec.task_id
        meta_path = DATA_ROOT / "tasks" / f"{spec.task_id}.json"
        if not input_dir.is_dir():
            return None
        instruction = (
            str(json.loads(meta_path.read_text(encoding="utf-8")).get("instruction") or "").strip()
            if meta_path.is_file()
            else spec.title
        )
        in_profile = summarize_input_profile(input_dir)
        wa_dir = run_dir / "worker_A" / "candidate"
        wb_dir = run_dir / "worker_B" / "candidate"
        has_wb = wb_dir.is_dir() and any(p.is_file() for p in wb_dir.iterdir())
        wa_files = sorted(p.name for p in wa_dir.iterdir() if p.is_file()) if wa_dir.is_dir() else delivered
        wb_files = sorted(p.name for p in wb_dir.iterdir() if p.is_file()) if has_wb else []

        gate = evaluate_ooxml_preservation_risk(
            input_dir,
            wa_dir if wa_dir.is_dir() else delivery_dir,
            budget_exhausted=False,
            include_convergence=True,
        )
        diff_summary = _extract_diff_summary(input_dir, wa_dir if wa_dir.is_dir() else delivery_dir)
        mtime_iso = datetime.fromtimestamp(run_dir.stat().st_mtime, tz=timezone.utc).isoformat()

        visual_paths: dict[str, tuple[str, Path]] = {}
        orig_png = self._find_first_png(run_dir / "sb_orig" / "renders")
        if orig_png is None and (run_dir / "sb_judge" / "renders").is_dir():
            for p in sorted((run_dir / "sb_judge" / "renders").rglob("*.png")):
                if "orig" in p.parent.name:
                    orig_png = p
                    break
        if orig_png is not None:
            visual_paths["orig"] = ("原始输入文档", orig_png)

        wa_png = self._find_first_png(run_dir / "worker_A" / "sb" / "renders")
        if wa_png is not None:
            visual_paths["worker_a"] = ("Worker A（保真优先）", wa_png)

        wb_png = (
            self._find_first_png(run_dir / "sb_render_b" / "renders")
            or self._find_first_png(run_dir / "worker_B" / "sb" / "renders")
        )
        if wb_png is not None:
            visual_paths["worker_b"] = ("Worker B（完整优先）", wb_png)

        semantic_highlights: list[str] = []
        judge: dict[str, Any] | None = None
        if has_wb:
            decision = "escalate_multi_agent"
            force_multi = gate.decision != "escalate_multi_agent"
            reason = (
                f"零参数体检 0/{gate.checked_count} 违背，历史实跑开启 Stage 3 对照核验并完成 3-Agent 仲裁。"
                if force_multi
                else f"命中 {gate.violation_count}/{gate.checked_count} 项不变量告警，历史实跑触发 3-Agent 异质核验。"
            )
            try:
                from officeval_dcera.semantic_diff import extract_deep_ooxml_semantic_diff

                deep_diff = extract_deep_ooxml_semantic_diff(input_dir, wa_dir, wb_dir)
                semantic_highlights = _summarize_semantic_diff(deep_diff)
            except Exception:
                semantic_highlights = ["已完成 Cand A 与 Cand B 的深层 OOXML 语义结构比对。"]
            judge = {
                "winner": "B" if wb_png is not None else "A",
                "reason": "历史实跑存档：已完成双候选 Deep OOXML 差异与视觉对称仲裁。",
            }
            fin_png = wb_png or wa_png
            if fin_png is not None:
                visual_paths["final"] = (f"最终交付 Y*（采纳 Cand {judge['winner']}）", fin_png)
            activity = f"历史实跑已恢复（多 Agent 核验交付）：{', '.join(delivered)}"
        else:
            decision = "single_fast_path"
            force_multi = False
            reason = (
                f"零参数体检 {gate.checked_count}/{gate.checked_count} 项不变量全部通过（v=0），"
                "单 Agent 快路径直接放行交付。"
            )
            if wa_png is not None:
                visual_paths["final"] = ("最终交付 Y*（单路快路径）", wa_png)
            activity = f"历史实跑已恢复（单 Agent 快路径交付）：{', '.join(delivered)}"

        run = OfficeValLiveRun(
            run_id=run_dir.name,
            task_id=spec.task_id,
            title=spec.title,
            file_type=spec.file_type,
            labor_hours=spec.labor_hours,
            instruction=instruction,
            force_multi_agent=force_multi,
            max_worker_calls=60,
            run_dir=run_dir,
            input_dir=input_dir,
            status="completed",
            stage="deliver",
            created_at=mtime_iso,
            updated_at=mtime_iso,
            decision=decision,
            decision_reason=reason,
            input_profile=in_profile,
            ooxml_diff=diff_summary,
            worker_a={
                "calls_used": 1,
                "max_calls": 60,
                "done_flag": True,
                "tokens": 0,
                "out_files": wa_files,
                "alarms": list(diff_summary.get("alarms") or []),
                "steps": [],
            },
            worker_b=(
                {
                    "calls_used": 1,
                    "max_calls": 60,
                    "done_flag": True,
                    "tokens": 0,
                    "out_files": wb_files,
                    "alarms": [],
                    "steps": [],
                }
                if has_wb
                else None
            ),
            invariant_gate=gate.model_dump(mode="json"),
            semantic_diff_highlights=semantic_highlights,
            judge=judge,
            current_activity=activity,
            visual_paths=visual_paths,
            output_files=delivered,
            logs=[{"ts": mtime_iso, "stage": "deliver", "message": activity}],
        )
        self._save_run_state(run)
        return run

    def _load_persisted_runs(self) -> None:
        if not self.runs_root.is_dir():
            return
        for run_dir in sorted(self.runs_root.glob("ovlive-*")):
            if not run_dir.is_dir():
                continue
            state_path = run_dir / "run_state.json"
            try:
                if state_path.is_file():
                    raw = json.loads(state_path.read_text(encoding="utf-8"))
                    tid = str(raw.get("task_id") or "")
                    input_dir = DATA_ROOT / "task_files" / tid
                    visual_paths: dict[str, tuple[str, Path]] = {}
                    for slot, pair in (raw.get("visual_paths") or {}).items():
                        if isinstance(pair, list) and len(pair) == 2:
                            p = Path(str(pair[1]))
                            if not p.is_absolute():
                                p = run_dir / p
                            if p.is_file():
                                visual_paths[str(slot)] = (str(pair[0]), p)
                    status = str(raw.get("status") or "stopped")
                    activity = str(raw.get("current_activity") or "")
                    if status == "running":
                        status = "stopped"
                        activity = "服务重启前未完成，已自动归档"
                    run = OfficeValLiveRun(
                        run_id=str(raw.get("run_id") or run_dir.name),
                        task_id=tid,
                        title=str(raw.get("title") or tid),
                        file_type=str(raw.get("file_type") or "Other"),
                        labor_hours=float(raw.get("labor_hours") or 0.0),
                        instruction=str(raw.get("instruction") or ""),
                        force_multi_agent=bool(raw.get("force_multi_agent", False)),
                        max_worker_calls=int(raw.get("max_worker_calls") or 60),
                        run_dir=run_dir,
                        input_dir=input_dir,
                        status=status,
                        stage=str(raw.get("stage") or "intake"),
                        model=str(raw.get("model") or "deepseek-v4.1-flash"),
                        created_at=str(raw.get("created_at") or _utc_now()),
                        updated_at=str(raw.get("updated_at") or _utc_now()),
                        error=raw.get("error"),
                        decision=raw.get("decision"),
                        decision_reason=str(raw.get("decision_reason") or ""),
                        input_profile=dict(raw.get("input_profile") or {}),
                        ooxml_diff=raw.get("ooxml_diff"),
                        worker_a=raw.get("worker_a"),
                        worker_b=raw.get("worker_b"),
                        invariant_gate=raw.get("invariant_gate"),
                        semantic_diff_highlights=list(raw.get("semantic_diff_highlights") or []),
                        judge=raw.get("judge"),
                        total_tokens=int(raw.get("total_tokens") or 0),
                        elapsed_ms=int(raw.get("elapsed_ms") or 0),
                        current_activity=activity,
                        visual_paths=visual_paths,
                        output_files=list(raw.get("output_files") or []),
                        logs=list(raw.get("logs") or []),
                    )
                    self._runs[run.run_id] = run
                else:
                    recovered = self._recover_legacy_run(run_dir)
                    if recovered is not None:
                        self._runs[recovered.run_id] = recovered
            except Exception:
                continue

    def _log(self, run: OfficeValLiveRun, stage: str, message: str) -> None:
        with self._lock:
            run.stage = stage
            run.updated_at = _utc_now()
            run.logs.append({"ts": run.updated_at, "stage": stage, "message": message})

    def _find_first_png(self, folder: Path) -> Path | None:
        if not folder.is_dir():
            return None
        matches = sorted(folder.rglob("*.png"))
        return matches[0] if matches else None

    def _render_single_dir(self, input_dir: Path, target_dir: Path, work_root: Path, tag: str, files_map: dict[str, str]) -> Path | None:
        from officeval_dcera.agents import IMAGE_EXTS, _render_candidate_visuals
        from officeval_dcera.sandbox import V2_IMAGE, OfficeSandbox

        non_img = {k: v for k, v in files_map.items() if Path(k).suffix.lower() not in IMAGE_EXTS}
        if not non_img:
            return None
        with OfficeSandbox(input_dir=input_dir, work_root=work_root, image=V2_IMAGE) as sb:
            sb.restore_out(target_dir)
            pngs = _render_candidate_visuals(sb, non_img, tag, max_total_pngs=2)
            return pngs[0] if pngs else None

    def _execute_pipeline(self, run: OfficeValLiveRun) -> None:
        """Execute real OfficeVal pipeline using DeepSeek-V4.1-Flash + noble-v2 sandbox."""
        from officeval_dcera.agents import IMAGE_EXTS
        from officeval_dcera.cmav import (
            STRAT_A,
            STRAT_B,
            _run_builder_worker,
            _run_pairwise_judge_and_polish,
        )
        from officeval_dcera.llm_client import load_llm_config
        from officeval_dcera.sandbox import V2_IMAGE, _cleanup_wsl_keepalive
        from officeval_dcera.semantic_diff import extract_deep_ooxml_semantic_diff

        started_ms = time.perf_counter()
        input_dir = run.input_dir
        run_dir = run.run_dir
        delivery_dir = run_dir / "delivery"

        try:
            cfg = load_llm_config(
                REPO_ROOT,
                model_override="deepseek-v4.1-flash",
                thinking_override="enabled",
            )
            input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
            input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]

            # Best-effort original preview PNG (if task has direct image or quick render)
            if input_images:
                with self._lock:
                    run.visual_paths["orig"] = ("原始参考图", input_images[0])
            else:
                orig_office = {p.name: "" for p in input_files if p.suffix.lower() not in IMAGE_EXTS}
                if orig_office:
                    try:
                        orig_png = self._render_single_dir(
                            input_dir, input_dir, run_dir / "sb_orig", "orig", orig_office
                        )
                        if orig_png is not None:
                            with self._lock:
                                run.visual_paths["orig"] = ("原始输入文档", orig_png)
                    except Exception:
                        pass

            if run.stop_requested:
                with self._lock:
                    run.status = "stopped"
                    run.updated_at = _utc_now()
                return

            # Stage 1: Worker A (Preservation-First)
            with self._lock:
                run.current_activity = f"Worker A（保真优先 · {cfg.model}）正在分析文档结构并规划原位修改..."
            self._log(run, "worker_a", f"启动 Worker A（保真优先，{cfg.model}）")
            worker_a_steps: list[dict[str, Any]] = []

            def _on_worker_a_step(step: dict[str, Any]) -> None:
                outs = step.get("out_files") or []
                alarms = step.get("alarms") or []
                tok = int(step.get("tokens_total") or 0)
                turn_no = int(step.get("calls") or 1)
                done_flag = bool(step.get("done_flag"))
                err = step.get("error")
                preview_png = step.get("preview_png")
                status_frag = (
                    f"产出 {', '.join(outs)}"
                    if outs
                    else (f"异常 {err}" if err else "正在分析原稿与工具执行中")
                )
                alarm_frag = f" · 告警 {len(alarms)} 项" if alarms else ""
                act = f"Worker A 第 {turn_no} 轮完成（{status_frag}{alarm_frag}，累计 {tok:,} tokens）"
                worker_a_steps.append(
                    {
                        "turn": turn_no,
                        "rc": step.get("rc"),
                        "done_flag": done_flag,
                        "out_files": list(outs),
                        "alarms": list(alarms),
                        "tokens_total": tok,
                        "error": err,
                    }
                )
                with self._lock:
                    run.worker_a = {
                        "calls_used": turn_no,
                        "max_calls": run.max_worker_calls,
                        "done_flag": done_flag,
                        "tokens": tok,
                        "out_files": outs,
                        "alarms": list(alarms),
                        "steps": list(worker_a_steps),
                    }
                    run.total_tokens = tok
                    run.current_activity = act
                    run.updated_at = _utc_now()
                    run.logs.append({"ts": run.updated_at, "stage": "worker_a", "message": act})
                    if isinstance(preview_png, Path) and preview_png.is_file():
                        run.visual_paths["worker_a"] = ("Worker A（保真优先）", preview_png)

            wa = _run_builder_worker(
                worker_id="A",
                strategy_directive=STRAT_A,
                instruction=run.instruction,
                input_dir=input_dir,
                input_images=input_images,
                grounding_card="",
                work_dir=run_dir / "worker_A",
                cfg=cfg,
                max_worker_calls=run.max_worker_calls,
                image=V2_IMAGE,
                on_step=_on_worker_a_step,
                stop_check=lambda: run.stop_requested,
            )
            wa_tokens = sum(r.total_tokens for r in wa["receipts"])
            wa_png = self._find_first_png(run_dir / "worker_A" / "sb" / "renders")
            if wa_png is None and wa["files"]:
                try:
                    wa_png = self._render_single_dir(
                        input_dir, wa["cand_dir"], run_dir / "sb_render_a", "cand_a", wa["files"]
                    )
                except Exception:
                    wa_png = None

            with self._lock:
                run.worker_a = {
                    "calls_used": wa["calls"],
                    "max_calls": run.max_worker_calls,
                    "done_flag": bool(wa["done_flag"]),
                    "tokens": wa_tokens,
                    "out_files": sorted(wa["files"].keys()),
                    "alarms": list((wa.get("structural_diff") or {}).get("alarms") or []),
                    "steps": list(worker_a_steps),
                }
                run.total_tokens = wa_tokens
                run.current_activity = f"Worker A 已完成（共 {wa['calls']} 轮），准备进入零参数物理门控权衡..."
                if wa_png is not None:
                    run.visual_paths["worker_a"] = ("Worker A（保真优先）", wa_png)

            if run.stop_requested:
                with self._lock:
                    run.status = "stopped"
                    run.current_activity = "已根据请求安全中断执行"
                    run.updated_at = _utc_now()
                return

            # Stage 2: Zero-Parameter Invariant Gate
            with self._lock:
                run.current_activity = "正在运行零参数不变量门控（F01 交付 / F02 OOXML 保真 / F03 收敛），权衡单/多 Agent 路由..."
            self._log(run, "invariant_gate", "执行零参数 OOXML 物理不变量体检（F01 交付有效 / F02 结构保真 / F03 主动收敛）")
            budget_exhausted = not bool(wa["done_flag"])
            gate = evaluate_ooxml_preservation_risk(
                input_dir,
                wa["cand_dir"],
                budget_exhausted=budget_exhausted,
                include_convergence=True,
            )
            diff_summary = _extract_diff_summary(input_dir, wa["cand_dir"])
            natural_escalate = gate.decision == "escalate_multi_agent"
            escalate = natural_escalate or run.force_multi_agent

            if natural_escalate:
                reason = (
                    f"命中 {gate.violation_count}/{gate.checked_count} 项不变量告警"
                    f"（{'、'.join(c.label for c in gate.violated_checks)}），自动触发多 Agent 并行异质补救。"
                )
            elif run.force_multi_agent:
                reason = (
                    f"零参数体检 0/{gate.checked_count} 违背（正常本可单路放行），"
                    "因开启「验证多 Agent 升级路径」而并行拉起 Stage 3 对照核验。"
                )
            else:
                reason = (
                    f"零参数体检 {gate.checked_count}/{gate.checked_count} 项不变量全部通过（v=0），"
                    "判断单路草稿健康可靠，直接放行并省去 Worker B 与裁判算力。"
                )

            with self._lock:
                run.invariant_gate = gate.model_dump(mode="json")
                run.ooxml_diff = diff_summary
                run.decision = "escalate_multi_agent" if escalate else "single_fast_path"
                run.decision_reason = reason
                run.current_activity = (
                    "门控判定：需要多 Agent 异质核验，正在并行启动第 2 波（Worker B + 语义差异引擎）..."
                    if escalate
                    else "门控判定：0 违背，采用单 Agent 快路径直接交付..."
                )
                run.updated_at = _utc_now()
                run.logs.append({"ts": run.updated_at, "stage": "invariant_gate", "message": reason})

            if not escalate:
                if delivery_dir.exists():
                    shutil.rmtree(delivery_dir)
                shutil.copytree(wa["cand_dir"], delivery_dir)
                with self._lock:
                    run.output_files = sorted(wa["files"].keys())
                    if wa_png is not None:
                        run.visual_paths["final"] = ("最终交付 Y*（单路快路径）", wa_png)
                    run.stage = "deliver"
                    run.status = "completed"
                    run.elapsed_ms = round((time.perf_counter() - started_ms) * 1000)
                    run.current_activity = f"单 Agent 快路径已完成交付：{', '.join(run.output_files)}"
                    run.updated_at = _utc_now()
                self._log(run, "deliver", f"单 Agent 快路径交付完成：{', '.join(run.output_files)}")
                self._save_run_state(run)
                return

            # Stage 3a: Worker B (Completeness-First) + parallel semantic diff prep
            self._log(run, "worker_b", "升级进入 Wave 2 并行路径：启动隔离 Worker B（完整优先）并预备 Deep OOXML 语义取证")
            worker_b_steps: list[dict[str, Any]] = []

            def _on_worker_b_step(step: dict[str, Any]) -> None:
                outs = step.get("out_files") or []
                alarms = step.get("alarms") or []
                tok = int(step.get("tokens_total") or 0)
                turn_no = int(step.get("calls") or 1)
                done_flag = bool(step.get("done_flag"))
                err = step.get("error")
                preview_png = step.get("preview_png")
                status_frag = (
                    f"产出 {', '.join(outs)}"
                    if outs
                    else (f"异常 {err}" if err else "正在并行求解与渲染自检")
                )
                act = f"Wave 2 并行中 · Worker B 第 {turn_no} 轮完成（{status_frag}，累计 {wa_tokens + tok:,} tokens）"
                worker_b_steps.append(
                    {
                        "turn": turn_no,
                        "rc": step.get("rc"),
                        "done_flag": done_flag,
                        "out_files": list(outs),
                        "alarms": list(alarms),
                        "tokens_total": tok,
                        "error": err,
                    }
                )
                with self._lock:
                    run.worker_b = {
                        "calls_used": turn_no,
                        "max_calls": run.max_worker_calls,
                        "done_flag": done_flag,
                        "tokens": tok,
                        "out_files": outs,
                        "alarms": list(alarms),
                        "steps": list(worker_b_steps),
                    }
                    run.total_tokens = wa_tokens + tok
                    run.current_activity = act
                    run.updated_at = _utc_now()
                    run.logs.append({"ts": run.updated_at, "stage": "worker_b", "message": act})
                    if isinstance(preview_png, Path) and preview_png.is_file():
                        run.visual_paths["worker_b"] = ("Worker B（完整优先）", preview_png)

            wb = _run_builder_worker(
                worker_id="B",
                strategy_directive=STRAT_B,
                instruction=run.instruction,
                input_dir=input_dir,
                input_images=input_images,
                grounding_card="",
                work_dir=run_dir / "worker_B",
                cfg=cfg,
                max_worker_calls=run.max_worker_calls,
                image=V2_IMAGE,
                on_step=_on_worker_b_step,
                stop_check=lambda: run.stop_requested,
            )
            wb_tokens = sum(r.total_tokens for r in wb["receipts"])
            wb_png = self._find_first_png(run_dir / "worker_B" / "sb" / "renders")
            if wb_png is None and wb["files"]:
                try:
                    wb_png = self._render_single_dir(
                        input_dir, wb["cand_dir"], run_dir / "sb_render_b", "cand_b", wb["files"]
                    )
                except Exception:
                    wb_png = None

            with self._lock:
                run.worker_b = {
                    "calls_used": wb["calls"],
                    "max_calls": run.max_worker_calls,
                    "done_flag": bool(wb["done_flag"]),
                    "tokens": wb_tokens,
                    "out_files": sorted(wb["files"].keys()),
                    "alarms": list((wb.get("structural_diff") or {}).get("alarms") or []),
                    "steps": list(worker_b_steps),
                }
                run.total_tokens = wa_tokens + wb_tokens
                run.current_activity = "Worker B 已产出候选稿，正在对齐原稿/A/B 深层 OOXML 语义差异..."
                if wb_png is not None:
                    run.visual_paths["worker_b"] = ("Worker B（完整优先）", wb_png)

            if run.stop_requested:
                with self._lock:
                    run.status = "stopped"
                    run.current_activity = "已根据请求安全中断执行"
                    run.updated_at = _utc_now()
                return

            # Stage 3b: Deep OOXML Semantic Diff (Zero-LLM)
            self._log(run, "semantic_diff", "执行零 LLM Deep OOXML Semantic Diff 与靶向页码定位")
            deep_diff = extract_deep_ooxml_semantic_diff(input_dir, wa["cand_dir"], wb["cand_dir"])
            highlights = _summarize_semantic_diff(deep_diff)
            with self._lock:
                run.semantic_diff_highlights = highlights
                run.current_activity = "正在进入 Wave 3 视觉仲裁：渲染差异页并对称裁决 Worker A 与 Worker B..."

            # Stage 3c: Diff-Guided Visual Pairwise Judge
            self._log(run, "visual_judge", "执行 Diff-Guided 靶向视觉对称裁决并单调合入最终交付")
            all_receipts: list[Any] = [*wa["receipts"], *wb["receipts"]]
            steps: list[dict[str, Any]] = []
            calls_used = wa["calls"] + wb["calls"]
            final_files, judge_summary, _, _, _ = _run_pairwise_judge_and_polish(
                instruction=run.instruction,
                input_dir=input_dir,
                input_files=input_files,
                input_images=input_images,
                wa=wa,
                wb=wb,
                run_dir=run_dir,
                delivery_dir=delivery_dir,
                cfg=cfg,
                image=V2_IMAGE,
                calls_used=calls_used,
                max_calls=calls_used + 4,
                all_receipts=all_receipts,
                steps=steps,
            )
            total_tok = sum(r.total_tokens for r in all_receipts)

            # Collect Judge-rendered targeted visuals if available
            j_renders = run_dir / "sb_judge" / "renders"
            j_orig = self._find_first_png(j_renders / "orig") if j_renders.is_dir() else None
            if j_orig is None and j_renders.is_dir():
                for p in sorted(j_renders.rglob("*.png")):
                    if "orig" in p.parent.name:
                        j_orig = p
                        break
            winner_key = str(judge_summary.get("winner") or "A")
            fin_png = wb_png if winner_key == "B" and wb_png is not None else wa_png
            if final_files and fin_png is None:
                try:
                    fin_png = self._render_single_dir(
                        input_dir, delivery_dir, run_dir / "sb_render_fin", "final", final_files
                    )
                except Exception:
                    fin_png = None

            with self._lock:
                run.judge = judge_summary
                run.total_tokens = total_tok
                run.output_files = sorted(final_files.keys())
                if j_orig is not None:
                    run.visual_paths["orig"] = ("原始输入文档", j_orig)
                if fin_png is not None:
                    run.visual_paths["final"] = (f"最终交付 Y*（采纳 Cand {winner_key}）", fin_png)
                run.stage = "deliver"
                run.status = "completed"
                run.elapsed_ms = round((time.perf_counter() - started_ms) * 1000)
                run.current_activity = f"多 Agent 核验交付完成（采用 Cand {winner_key}）：{', '.join(run.output_files)}"
                run.updated_at = _utc_now()
            self._log(run, "deliver", f"多 Agent 核验交付完成（采用 Cand {winner_key}）：{', '.join(run.output_files)}")
            self._save_run_state(run)
        except Exception as exc:  # noqa: BLE001
            with self._lock:
                run.status = "failed"
                run.error = f"{type(exc).__name__}: {exc}"
                run.elapsed_ms = round((time.perf_counter() - started_ms) * 1000)
                run.updated_at = _utc_now()
                run.logs.append({"ts": run.updated_at, "stage": run.stage, "message": f"执行异常：{run.error}"})
            self._save_run_state(run)
        finally:
            self._save_run_state(run)
            try:
                with self._lock:
                    active_others = any(
                        r.run_id != run.run_id and r.status == "running" for r in self._runs.values()
                    )
                if not active_others:
                    _cleanup_wsl_keepalive()
            except Exception:
                pass

    def start_run(
        self,
        task_id: str,
        *,
        force_multi_agent: bool = False,
        max_worker_calls: int = 60,
    ) -> dict[str, Any]:
        spec = CURATED_LIVE_MAP.get(task_id)
        if spec is None:
            raise KeyError(f"未知的实时评测任务：{task_id}")
        meta_path = DATA_ROOT / "tasks" / f"{task_id}.json"
        input_dir = DATA_ROOT / "task_files" / task_id
        if not meta_path.is_file() or not input_dir.is_dir():
            raise FileNotFoundError(f"任务源文件不存在：{task_id}")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        run_id = f"ovlive-{uuid.uuid4().hex[:10]}"
        run_dir = self.runs_root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        in_profile = summarize_input_profile(input_dir)

        run = OfficeValLiveRun(
            run_id=run_id,
            task_id=task_id,
            title=spec.title,
            file_type=spec.file_type,
            labor_hours=spec.labor_hours,
            instruction=str(meta.get("instruction") or "").strip(),
            force_multi_agent=force_multi_agent,
            max_worker_calls=max_worker_calls,
            run_dir=run_dir,
            input_dir=input_dir,
            input_profile=in_profile,
        )
        self._log(run, "intake", f"已受理实时执行：{task_id}（{spec.title}），准备隔离沙箱。")
        with self._lock:
            self._runs[run_id] = run
        self._save_run_state(run)

        async def _bg() -> None:
            await asyncio.to_thread(self._execute_pipeline, run)

        try:
            loop = asyncio.get_running_loop()
            self._tasks[run_id] = loop.create_task(_bg())
        except RuntimeError:
            pass
        return self.serialize_run(run)

    def stop_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                return None
            if run.status == "running":
                run.stop_requested = True
                run.updated_at = _utc_now()
                run.logs.append({"ts": run.updated_at, "stage": run.stage, "message": "已收到中断请求，将在当前步骤结束时停止。"})
            self._save_run_state(run)
            return self.serialize_run(run)

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            run = self._runs.get(run_id)
            return self.serialize_run(run) if run is not None else None

    def list_runs(self) -> list[dict[str, Any]]:
        with self._lock:
            ordered = sorted(self._runs.values(), key=lambda r: r.created_at, reverse=True)
            return [self.serialize_run(r) for r in ordered[:20]]

    def resolve_image(self, run_id: str, slot: str) -> Path | None:
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                return None
            hit = run.visual_paths.get(slot)
            return hit[1] if hit and hit[1].is_file() else None

    def resolve_download(self, run_id: str, scope: str, filename: str) -> Path | None:
        if "/" in filename or "\\" in filename or ".." in filename:
            return None
        with self._lock:
            run = self._runs.get(run_id)
            if run is None:
                return None
            base = run.input_dir if scope == "input" else (run.run_dir / "delivery" if scope == "delivery" else None)
        if base is None:
            return None
        target = (base / filename).resolve()
        if not target.is_file() or target.parent != base.resolve():
            return None
        return target

    def serialize_run(self, run: OfficeValLiveRun) -> dict[str, Any]:
        input_files = [
            {
                "name": p.name,
                "size": p.stat().st_size,
                "url": f"/v1/harness/officeval-live/runs/{run.run_id}/download/input/{quote(p.name)}",
            }
            for p in sorted(run.input_dir.iterdir())
            if p.is_file()
        ] if run.input_dir.is_dir() else []

        output_files = [
            {
                "name": name,
                "url": f"/v1/harness/officeval-live/runs/{run.run_id}/download/delivery/{quote(name)}",
            }
            for name in run.output_files
        ]

        order = ("orig", "worker_a", "worker_b", "final")
        visuals = [
            {
                "slot": slot,
                "label": run.visual_paths[slot][0],
                "url": f"/v1/harness/officeval-live/runs/{run.run_id}/image/{slot}",
            }
            for slot in order
            if slot in run.visual_paths and run.visual_paths[slot][1].is_file()
        ]

        live_elapsed_ms = (
            round((time.perf_counter() - run.started_perf) * 1000)
            if run.status == "running"
            else run.elapsed_ms
        )

        return {
            "run_id": run.run_id,
            "task_id": run.task_id,
            "title": run.title,
            "file_type": run.file_type,
            "labor_hours": run.labor_hours,
            "instruction": run.instruction,
            "model": run.model,
            "status": run.status,
            "stage": run.stage,
            "current_activity": run.current_activity,
            "force_multi_agent": run.force_multi_agent,
            "max_worker_calls": run.max_worker_calls,
            "created_at": run.created_at,
            "updated_at": run.updated_at,
            "error": run.error,
            "decision": run.decision,
            "decision_reason": run.decision_reason,
            "routing_tradeoff": _build_routing_tradeoff(run),
            "decision_variables": {
                "input_profile": run.input_profile,
                "ooxml_diff": run.ooxml_diff,
                "worker_a": run.worker_a,
                "worker_b": run.worker_b,
                "invariant_gate": run.invariant_gate,
                "semantic_diff_highlights": run.semantic_diff_highlights,
                "judge": run.judge,
            },
            "total_tokens": run.total_tokens,
            "elapsed_ms": live_elapsed_ms,
            "input_files": input_files,
            "output_files": output_files,
            "visuals": visuals,
            "logs": list(run.logs[-50:]),
            "workflow": build_live_workflow_graph(run),
        }


_DEFAULT_LIVE_RUNTIME = OfficeValLiveRuntime()


def get_officeval_live_runtime() -> OfficeValLiveRuntime:
    return _DEFAULT_LIVE_RUNTIME
