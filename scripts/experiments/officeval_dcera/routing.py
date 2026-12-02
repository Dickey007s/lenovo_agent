"""Observable-feature Quantitative Single-vs-Multi Admission & Escalation Gate.

Zero task-ID hardcoding. Zero label leakage.
Computes two interpretable, task-agnostic signals:
  1. Pre-Execution Complexity Profile C_pre in [0, 1] from /input files & instruction.
  2. Post-Draft Escalation Risk R_post(Y_A) in [0, 1] from Worker A's draft, OOXML
     structural fingerprint diff, preservation alarms, and execution telemetry.

Directly bridges the experimental C-MAV v2 harness and Demo 2's server-owned
`TopologyAdmission` decision model.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .sandbox import ALLOWED_DELIVERY_EXTS, compute_ooxml_fingerprint, compute_structural_diff

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
VISUAL_LAYOUT_CUES = (
    "排版", "版式", "美化", "居中", "对齐", "页眉", "页脚", "页码", "边框", "图表", "柱状图",
    "折线图", "饼图", "流程图", "示意图", "封面", "目录", "母版", "动画", "切换", "字体", "行距",
    "分栏", "页边距", "横向", "纵向", "压缩到", "一页", "两页", "截图", "参考图", "如图", "样式",
    "layout", "format", "reformat", "beautify", "chart", "align", "margin", "font", "slide", "visual",
)


@dataclass
class ComplexityProfile:
    """Zero-LLM pre-execution structural complexity & risk profile in [0, 1]."""

    c_pre: float
    components: dict[str, float]
    reasons: list[str]
    input_file_count: int
    office_file_count: int
    image_count: int
    embedded_media_count: int
    total_formulas: int
    instruction_chars: int
    use_grounding_specialist: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PostDraftRisk:
    """Zero-LLM post-draft risk signal R_post(Y_A) in [0, 1] for adaptive escalation."""

    r_post: float
    components: dict[str, float]
    reasons: list[str]
    alarms: list[str]
    structural_diff: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AdaptiveGateVerdict:
    mode: str  # "single_fast_path" | "parallel_cmav" | "escalated_cmav"
    c_pre: float
    r_post: float | None
    pre_threshold: float
    post_threshold: float
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_task_complexity_profile(instruction: str, input_dir: Path) -> ComplexityProfile:
    """Quantify pre-execution task complexity purely from observable workspace & instruction."""
    files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    images = [p for p in files if p.suffix.lower() in IMAGE_EXTS]
    office_files = [p for p in files if p.suffix.lower() in ALLOWED_DELIVERY_EXTS]
    exts = {p.suffix.lower() for p in office_files}

    embedded_media = 0
    total_formulas = 0
    total_sheets = 0
    total_slides = 0
    total_paragraphs = 0
    total_tables = 0
    has_macro = False
    for p in office_files:
        fp = compute_ooxml_fingerprint(p)
        embedded_media += int(fp.get("media_count", 0) or 0)
        total_formulas += int(fp.get("formula_count", 0) or 0)
        total_sheets += len(fp.get("sheets") or [])
        total_slides += int(fp.get("slides", 0) or 0)
        total_paragraphs += int(fp.get("paragraphs", 0) or 0)
        total_tables += int(fp.get("tables", 0) or 0)
        if fp.get("has_vba"):
            has_macro = True

    components: dict[str, float] = {}
    reasons: list[str] = []

    # 1. Multimodal signal (standalone reference images or embedded screenshots)
    if images:
        components["multimodal"] = 0.25
        reasons.append(f"standalone_reference_images:{len(images)}")
    elif embedded_media >= 2:
        components["multimodal"] = 0.15
        reasons.append(f"embedded_media:{embedded_media}")
    else:
        components["multimodal"] = 0.0

    # 2. Coupled structural preservation-propagation tension
    coupled = 0.0
    if len(office_files) >= 2:
        coupled += 0.15
        reasons.append(f"multi_office_files:{len(office_files)}")
    if total_formulas >= 5 or total_sheets >= 3 or has_macro:
        coupled += 0.15
        reasons.append(f"workbook_complexity:sheets={total_sheets},formulas={total_formulas},vba={has_macro}")
    if total_slides >= 10:
        coupled += 0.15
        reasons.append(f"large_deck:slides={total_slides}")
    if total_paragraphs >= 50 or total_tables >= 4:
        coupled += 0.15
        reasons.append(f"rich_docx:paras={total_paragraphs},tables={total_tables}")
    components["coupled_structure"] = min(0.30, round(coupled, 3))

    # 3. Specification density (length & explicit constraint clauses)
    inst_len = len(instruction)
    clause_hits = len(re.findall(r"(?:^|\n)\s*(?:\d+[\.、\)）]|[一二三四五六七八九十]+、|[-*•])", instruction))
    spec_score = 0.0
    if inst_len >= 500:
        spec_score += 0.15
        reasons.append(f"long_instruction:{inst_len}_chars")
    elif inst_len >= 220:
        spec_score += 0.08
    if clause_hits >= 4:
        spec_score += 0.10
        reasons.append(f"multi_clause_spec:{clause_hits}_clauses")
    components["spec_density"] = min(0.20, round(spec_score, 3))

    # 4. Visual / layout / formatting cue density
    low_inst = instruction.lower()
    cue_count = sum(1 for cue in VISUAL_LAYOUT_CUES if cue in low_inst)
    if cue_count >= 3:
        components["visual_layout"] = 0.15
        reasons.append(f"visual_layout_cues:{cue_count}")
    elif cue_count >= 1:
        components["visual_layout"] = 0.08
    else:
        components["visual_layout"] = 0.0

    # 5. Cross-format heterogeneity (e.g., PDF + DOCX or XLSX + PPTX)
    if len(exts) >= 2:
        components["cross_format"] = 0.15
        reasons.append(f"cross_format_inputs:{sorted(exts)}")
    else:
        components["cross_format"] = 0.0

    c_pre = min(1.0, round(sum(components.values()), 3))
    use_grounding = bool(images) or inst_len >= 500 or embedded_media >= 4

    return ComplexityProfile(
        c_pre=c_pre,
        components=components,
        reasons=reasons,
        input_file_count=len(files),
        office_file_count=len(office_files),
        image_count=len(images),
        embedded_media_count=embedded_media,
        total_formulas=total_formulas,
        instruction_chars=inst_len,
        use_grounding_specialist=use_grounding,
    )


def compute_post_draft_risk(
    *,
    profile: ComplexityProfile,
    input_dir: Path,
    cand_dir: Path,
    out_files: dict[str, str],
    integrity: dict[str, list[str]],
    done_flag: bool,
    calls_used: int,
    max_worker_calls: int,
) -> PostDraftRisk:
    """Quantify post-draft uncertainty & preservation risk R_post(Y_A) in [0, 1]."""
    diff = compute_structural_diff(input_dir, cand_dir)
    alarms = list(diff.get("alarms") or [])
    components: dict[str, float] = {}
    reasons: list[str] = []

    if not out_files or integrity:
        components["invalid_or_empty"] = 1.0
        reasons.append("empty_output" if not out_files else f"ooxml_integrity_failed:{list(integrity.keys())}")
    else:
        components["invalid_or_empty"] = 0.0

    # Preservation / structural alarms from OOXML fingerprint diff
    severe_alarms = [a for a in alarms if any(k in a for k in ("formula_drop", "macro_dropped", "chart_drop", "paragraph_collapse", "table_drop", "slide_count_drop", "missing_deliverables"))]
    minor_alarms = [a for a in alarms if a not in severe_alarms]
    if severe_alarms:
        components["preservation_alarm"] = 0.45
        reasons.append(f"severe_structural_alarms:{severe_alarms[:4]}")
    elif minor_alarms:
        components["preservation_alarm"] = 0.20
        reasons.append(f"minor_structural_alarms:{minor_alarms[:4]}")
    else:
        components["preservation_alarm"] = 0.0

    # Trajectory struggle signal: hit worker budget without declaring verified completion
    if not done_flag and calls_used >= max_worker_calls:
        components["horizon_exhausted"] = 0.35
        reasons.append(f"worker_exhausted_budget:{calls_used}/{max_worker_calls}")
    elif not done_flag:
        components["horizon_exhausted"] = 0.20
        reasons.append("worker_not_marked_done")
    else:
        components["horizon_exhausted"] = 0.0

    # Residual complexity prior carry-over
    prior_carry = round(0.35 * profile.c_pre, 3)
    components["complexity_prior"] = prior_carry
    if prior_carry >= 0.15:
        reasons.append(f"elevated_pre_complexity:{profile.c_pre:.2f}")

    r_post = min(1.0, round(sum(components.values()), 3))
    return PostDraftRisk(
        r_post=r_post,
        components=components,
        reasons=reasons,
        alarms=alarms,
        structural_diff=diff,
    )


def decide_pre_topology(
    profile: ComplexityProfile,
    *,
    pre_threshold: float = 0.60,
) -> AdaptiveGateVerdict:
    """Decide before execution whether to launch parallel C-MAV immediately or probe with Worker A first."""
    if profile.c_pre >= pre_threshold:
        return AdaptiveGateVerdict(
            mode="parallel_cmav",
            c_pre=profile.c_pre,
            r_post=None,
            pre_threshold=pre_threshold,
            post_threshold=0.35,
            reasons=[f"c_pre({profile.c_pre:.2f})>=pre_threshold({pre_threshold:.2f})"] + profile.reasons,
        )
    return AdaptiveGateVerdict(
        mode="single_probe_first",
        c_pre=profile.c_pre,
        r_post=None,
        pre_threshold=pre_threshold,
        post_threshold=0.35,
        reasons=[f"c_pre({profile.c_pre:.2f})<pre_threshold({pre_threshold:.2f})"] + profile.reasons,
    )


def decide_post_escalation(
    profile: ComplexityProfile,
    post_risk: PostDraftRisk,
    *,
    pre_threshold: float = 0.60,
    post_threshold: float = 0.35,
) -> AdaptiveGateVerdict:
    """Decide after Worker A finishes whether to accept Single fast-path or escalate to Multi-Agent C-MAV."""
    if post_risk.r_post >= post_threshold:
        return AdaptiveGateVerdict(
            mode="escalated_cmav",
            c_pre=profile.c_pre,
            r_post=post_risk.r_post,
            pre_threshold=pre_threshold,
            post_threshold=post_threshold,
            reasons=[f"r_post({post_risk.r_post:.2f})>=post_threshold({post_threshold:.2f})"] + post_risk.reasons,
        )
    return AdaptiveGateVerdict(
        mode="single_fast_path",
        c_pre=profile.c_pre,
        r_post=post_risk.r_post,
        pre_threshold=pre_threshold,
        post_threshold=post_threshold,
        reasons=[f"r_post({post_risk.r_post:.2f})<post_threshold({post_threshold:.2f})"] + post_risk.reasons,
    )
