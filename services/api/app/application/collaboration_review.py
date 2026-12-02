"""Evidence-linked handoff assessments, not a semantic truth verifier."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

from packages.contracts.harness_models import AgentControlLoopEvidenceAnchor


WorkerRole = Literal["source_analysis", "dependency_review", "synthesis_review"]


class DependencyAssessmentDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contribution_id: str = Field(min_length=1, max_length=160)
    verdict: Literal["supported", "conflict", "insufficient"]
    explanation: str = Field(min_length=1, max_length=500)
    finding_indices: list[StrictInt] = Field(default_factory=list, max_length=6)


class DependencyAssessment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    contribution_id: str = Field(min_length=1, max_length=160)
    verdict: Literal["supported", "conflict", "insufficient"]
    explanation: str = Field(min_length=1, max_length=500)
    finding_ids: tuple[str, ...] = ()
    evidence_anchors: tuple[AgentControlLoopEvidenceAnchor, ...] = ()


def worker_role(parent_count: int) -> WorkerRole:
    return "source_analysis" if parent_count == 0 else "dependency_review" if parent_count == 1 else "synthesis_review"


def worker_duty(parent_count: int) -> str:
    if not parent_count:
        return (
            "职责：独立来源分析（C-MAV Wave 1）。只根据批准原文形成带精确原文锚点的发现，"
            "明确区分目标结论与未提及/保留项，不得跨文件臆测；dependency_assessments 必须为空。"
        )
    if parent_count == 1:
        return (
            "职责：认知隔离交叉核对（C-MAV Wave 2 单前序核验）。"
            "逐一核对 dependency_context，不得把前序摘要当作证据，必须回到批准原文独立验伪。"
            "遵守双契约互斥原则：仅对与原文事实矛盾或遗漏之处标 conflict/insufficient，不得将合法目标整理误报为回归。"
            "对每个 contribution_id 返回且只返回一条 dependency_assessments（supported / conflict / insufficient），"
            "finding_indices 指向本次 findings 的从 0 开始序号；supported/conflict 必须绑定前序来源原文引用，冲突必须保留。"
        )
    return (
        "职责：成对交叉核验与综合裁决（C-MAV Wave 2 Pairwise Cross-Review）。"
        "将多份独立前序成果置于同一批准原文标尺下对称比对：逐一核查每份 contribution_id 的事实覆盖、数值/条款一致性与保留边界，"
        "不得将前序摘要当作直接证据，也不得丢弃前序已核验通过的原文结论。"
        "对每个 contribution_id 返回且只返回一条 dependency_assessments（supported / conflict / insufficient），"
        "explanation 写明比对依据，finding_indices 指向本次 findings 的从 0 开始序号；"
        "supported/conflict 必须关联前序来源可定位引用，冲突与缺口必须保留，不得为通过检查而强行改成 supported。"
    )


class MonotonicAdoptionDecision(BaseModel):
    """Server-owned bilateral monotonic check for Wave 2 synthesis/refinement adoption."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    adopt_candidate: bool
    reason: str
    supported_count: int = 0
    conflict_count: int = 0
    insufficient_count: int = 0
    preserved_parent_refs: tuple[str, ...] = ()
    dropped_parent_refs: tuple[str, ...] = ()


def evaluate_monotonic_contribution_adoption(
    *,
    parent_verified_refs: set[str],
    candidate_verified_refs: set[str],
    assessments: tuple[DependencyAssessment, ...],
) -> MonotonicAdoptionDecision:
    """Enforce C-MAV bilateral monotonic protection on Wave 2 cross-review contributions.

    Prevents unilateral false-positive poisoning or silent coverage regression:
      - Any unresolved conflict/insufficient assessment blocks automatic overwrite;
      - When all parents are supported, candidate must cover at least one verified ref
        and report any dropped parent refs explicitly so prior Wave 1 artifacts remain preserved.
    """
    supported = sum(1 for item in assessments if item.verdict == "supported")
    conflicts = sum(1 for item in assessments if item.verdict == "conflict")
    insufficient = sum(1 for item in assessments if item.verdict == "insufficient")
    preserved = tuple(sorted(parent_verified_refs & candidate_verified_refs))
    dropped = tuple(sorted(parent_verified_refs - candidate_verified_refs))

    if conflicts > 0:
        return MonotonicAdoptionDecision(
            adopt_candidate=False,
            reason="检测到前序原文冲突，按双向仲裁保留双方证据并暂停自动覆盖。",
            supported_count=supported,
            conflict_count=conflicts,
            insufficient_count=insufficient,
            preserved_parent_refs=preserved,
            dropped_parent_refs=dropped,
        )
    if insufficient > 0:
        return MonotonicAdoptionDecision(
            adopt_candidate=False,
            reason="前序核验存在证据不足项，保留已有已采用成果并等待补充核对。",
            supported_count=supported,
            conflict_count=conflicts,
            insufficient_count=insufficient,
            preserved_parent_refs=preserved,
            dropped_parent_refs=dropped,
        )
    if not candidate_verified_refs:
        return MonotonicAdoptionDecision(
            adopt_candidate=False,
            reason="新候选缺少可定位来源引用，按单调门控保留前序已采用成果。",
            supported_count=supported,
            conflict_count=conflicts,
            insufficient_count=insufficient,
            preserved_parent_refs=preserved,
            dropped_parent_refs=dropped,
        )
    return MonotonicAdoptionDecision(
        adopt_candidate=True,
        reason="成对核验全部支持且具备可定位来源引用，允许单调合入成果版本。",
        supported_count=supported,
        conflict_count=conflicts,
        insufficient_count=insufficient,
        preserved_parent_refs=preserved,
        dropped_parent_refs=dropped,
    )


def validate_dependency_assessments(drafts, contexts, candidate_findings, resolved_findings):
    """Bind model judgments to exact parents and independently located evidence."""
    expected = {item.contribution_id: item for item in contexts}
    if len(drafts) != len(expected) or {item.contribution_id for item in drafts} != set(expected):
        raise ValueError("每份前序成果必须且只能核对一次，不能漏项或引用其他贡献。")
    resolved = {item.finding_id: item for item in resolved_findings}
    assessments = []
    for draft in drafts:
        if len(set(draft.finding_indices)) != len(draft.finding_indices) or any(
            index < 0 or index >= len(candidate_findings) for index in draft.finding_indices
        ):
            raise ValueError("交叉核对引用了不存在或重复的发现序号。")
        ids = [candidate_findings[index].finding_id for index in draft.finding_indices]
        if any(finding_id not in resolved for finding_id in ids):
            raise ValueError("交叉核对引用的发现尚未通过原文定位。")
        parent_refs = set(expected[draft.contribution_id].source_file_refs)
        anchors = tuple(anchor for finding_id in ids for anchor in resolved[finding_id].evidence_anchors
                        if anchor.file_ref in parent_refs)
        if draft.verdict != "insufficient" and not anchors:
            raise ValueError("支持或冲突判断必须有该前序成果来源的可定位引用。")
        assessments.append(DependencyAssessment(contribution_id=draft.contribution_id, verdict=draft.verdict,
                                               explanation=draft.explanation, finding_ids=tuple(ids), evidence_anchors=anchors))
    return tuple(assessments)
