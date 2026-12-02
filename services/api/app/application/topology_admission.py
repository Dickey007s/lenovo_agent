"""Deterministic topology admission for the bounded Demo 2 slice.

This module only decides an execution shape from server-validated plan facts.
It never assigns a score or predicts a cost/SLA. A model proposal cannot bypass gates.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from services.api.app.application.harness_runtime import HarnessPlan


TopologyMode = Literal[
    "single_controller", "fixed_workflow", "adaptive_readonly_workers"
]

RuleCode = Literal["T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08", "T09", "T10", "T11", "T12", "T13"]
RULE_NAMES: dict[RuleCode, str] = {
    "T01": "可独立开始的工作不足两项", "T02": "包含人工确认或写入意图",
    "T03": "保留主控处理", "T04": "超出单批委派范围",
    "T05": "同职能同结构资料", "T06": "同一目录或职能",
    "T07": "来源分组信息不全", "T08": "调用预算不足",
    "T09": "剩余执行时间不足", "T10": "允许委派独立只读工作",
    "T11": "根据新发现追加核对", "T12": "用户改选单主控",
    "T13": "未传目录信息的兼容判定",
}


class TopologyRuleHit(BaseModel):
    code: RuleCode
    label: str


def rule_hit(code: RuleCode) -> TopologyRuleHit:
    return TopologyRuleHit(code=code, label=RULE_NAMES[code])


class TopologyAdmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admission_version: Literal["topology-admission.v1"] = "topology-admission.v1"
    mode: TopologyMode
    work_unit_breadth: int = Field(ge=1)
    independent_branch_count: int = Field(ge=0)
    dependency_parallelism: int = Field(ge=0)
    source_span: int = Field(ge=1)
    remaining_model_calls: int = Field(ge=0)
    remaining_time_seconds: int = Field(ge=0)
    external_action: Literal["none"] = "none"
    reasons: list[str] = Field(min_length=1, max_length=8)
    rule_trail: list[TopologyRuleHit] = Field(default_factory=list)
    user_confirmation_required: bool = True


def admit_topology(
    plan: "HarnessPlan",
    *,
    remaining_model_calls: int,
    remaining_time_seconds: int,
    source_facts: dict[str, dict[str, object]] | None = None,
    allow_adaptive_waves: bool = False,
) -> TopologyAdmission:
    """Choose the smallest safe topology using only validated server facts."""

    breadth = len(plan.units)
    independent = sum(1 for unit in plan.units if not unit.depends_on)
    refs = {ref for unit in plan.units for ref in unit.input_file_refs}
    dependent = sum(1 for unit in plan.units if unit.depends_on)
    risky = any(unit.side_effect != "none" or unit.requires_human_gate for unit in plan.units)
    def group(ref: str) -> str:
        value = (source_facts or {}).get(ref, {}).get("display_group")
        return value.strip() if isinstance(value, str) else ""

    structure_keys = {
        (
            group(ref),
            str((source_facts or {}).get(ref, {}).get("mime", "")),
            str((source_facts or {}).get(ref, {}).get("kind", "")),
            jsonable_columns((source_facts or {}).get(ref, {}).get("columns")),
        )
        for ref in refs
    }
    source_groups = {group(ref) for ref in refs}
    # A source structure is only a positive signal when the server has a
    # non-empty frozen group fact for every referenced file.  Independent
    # units from one directory/function stay on the conservative workflow;
    # adaptive workers are reserved for genuinely cross-function material.
    complete_source_groups = bool(refs) and all(group(ref) for ref in refs)
    same_display_group = complete_source_groups and len(source_groups) == 1
    same_structured_source_set = len(refs) >= 3 and len(structure_keys) == 1 and complete_source_groups
    reasons: list[str] = [f"已校验 {breadth} 个工作单元，涉及 {len(refs)} 份来源材料。"]

    if independent < 2:
        rule: RuleCode = "T01"
        mode: TopologyMode = "single_controller"
        reasons.append("独立分支少于 2 条，保持单 Controller 以避免伪造并行度。")
    elif risky:
        rule = "T02"
        mode = "fixed_workflow"
        reasons.append("计划包含人工门或副作用意图，先使用固定流程，不启动只读 Worker。")
    elif allow_adaptive_waves and plan.execution_approach is not None and (
        plan.execution_approach.mode == "primary" or plan.execution_approach.benefit == "none"
    ):
        rule = "T03"
        mode = "single_controller"
        reasons.append("工作项不等于 Agent：本次由主 Agent 统一处理，不额外组队。")
        reasons.append(plan.execution_approach.reason)
    elif independent > 3 and not allow_adaptive_waves:
        rule = "T04"
        mode = "fixed_workflow"
        reasons.append("独立分支超过 3 条受限 Worker 上限，保持固定流程并分批核对。")
    elif same_structured_source_set:
        rule = "T05"
        mode = "fixed_workflow"
        reasons.append("多个独立工作包来自同结构同职能资料，先用固定流程避免把同源拆成伪并行。")
    elif complete_source_groups and same_display_group and not (allow_adaptive_waves and len(refs) > 1):
        rule = "T06"
        mode = "fixed_workflow"
        reasons.append("多个独立工作包来自同一目录/职能，先用固定流程避免把同源拆成伪并行。")
    elif source_facts is not None and not complete_source_groups:
        rule = "T07"
        mode = "fixed_workflow"
        reasons.append("来源结构事实不完整或未能证明跨职能，保持固定流程。")
    elif remaining_model_calls < independent + 1:
        rule = "T08"
        mode = "fixed_workflow"
        reasons.append("剩余模型调用不足以覆盖独立分支及合入校验，保持固定流程。")
    elif remaining_time_seconds < 20:
        rule = "T09"
        mode = "fixed_workflow"
        reasons.append("剩余 Agent 执行时间不足，保持固定流程。")
    else:
        rule = "T10" if complete_source_groups else "T13"
        mode = "adaptive_readonly_workers"
        reasons.append(f"{independent} 项工作可以独立处理；每批最多同时执行 3 项。")
        if dependent > 0 and remaining_model_calls >= independent + dependent + 1:
            reasons.append(
                f"满足 C-MAV 分波协作结构：{independent} 项独立只读分析后由 {dependent} 项下游交叉核验并单调合入，避免单轨迹过载与退步覆盖。"
            )
        if allow_adaptive_waves and plan.execution_approach is not None:
            reasons.append(f"模型提出的委派理由：{plan.execution_approach.reason}")
    return TopologyAdmission(
        mode=mode,
        work_unit_breadth=breadth,
        independent_branch_count=independent,
        dependency_parallelism=max(0, independent - dependent),
        source_span=len(refs),
        remaining_model_calls=max(0, remaining_model_calls),
        remaining_time_seconds=max(0, remaining_time_seconds),
        reasons=reasons,
        rule_trail=[rule_hit(rule)],
        # Only the high-cost adaptive route needs an explicit human
        # confirmation.  Single-controller and fixed-workflow routes are
        # already the conservative default and must not create a phantom gate.
        user_confirmation_required=mode == "adaptive_readonly_workers",
    )


# Descriptive alias used by callers that treat admission as a policy engine.
evaluate_topology_admission = admit_topology


def jsonable_columns(value: object) -> tuple[str, ...]:
    """Normalize server preview schema into a deterministic admission fact."""
    if not isinstance(value, list):
        return ()
    return tuple(str(item) for item in value)
