"""Same office instruction and proposed review; vary only the source evidence."""

import pytest

from packages.contracts.harness_models import AgentControlLoopFindingReview
from services.api.app.application.harness_runtime import (
    HarnessEvidenceQuote,
    HarnessFinding,
    HarnessRuntime,
    HarnessTaskResult,
)

RULE = "forte-1111111111111111"
RECORD = "forte-2222222222222222"
EXPECTED = "本批次中文版周二交接"
OPPOSING = "本批次中文版周三交接"


@pytest.mark.parametrize(
    ("record", "status", "human_choice"),
    [(OPPOSING, "exact", True),
     ("本批次英文版周三交接", "unavailable", False),
     (f"第一次复印：{OPPOSING}\n第二次复印：{OPPOSING}", "ambiguous", False)],
)
def test_proposed_schedule_conflict_requires_a_located_opposing_line(record, status, human_choice):
    review = AgentControlLoopFindingReview.model_validate({
        "requires_human_decision": True, "question": "本次采用哪个交接日？",
        "why_human": "排期与交接记录存在两个不同日期。",
        "options": [{"option_id": key, "label": day, "meaning": f"采用{day}交接",
                     "agent_next_step": "记录选定的口径。", "next_instruction": f"按{day}核对交接记录。"}
                    for key, day in [("A", "周二"), ("B", "周三")]],
        "recommended_option_id": "A", "recommendation_reason": "仅供核对，不代替决定。",
        "after_confirmation": "按选择生成分析说明，不改变排期。",
    })
    finding = HarnessFinding(title="中文版交接日期", detail="核对排期与实际交接记录。",
                             file_refs=[RULE, RECORD], review=review,
                             evidence_quotes=[
                                 HarnessEvidenceQuote(file_ref=RULE, role="expected", label="排期", quote=EXPECTED),
                                 HarnessEvidenceQuote(file_ref=RECORD, role="contradiction", label="交接", quote=OPPOSING),
                             ])
    resolution = HarnessRuntime._resolve_evidence_anchors(
        HarnessTaskResult(summary="核对中文版交接日期", findings=[finding], review_required=True),
        [{"file_ref": RULE, "kind": "text", "text": EXPECTED},
         {"file_ref": RECORD, "kind": "text", "text": record}])

    assert resolution.result is not None
    kept, = resolution.result.findings
    assert any(a.role == "expected" for a in kept.evidence_anchors)
    assert (kept.review is not None and kept.review.requires_human_decision) == human_choice
    opposing, = [r for r in kept.evidence_resolutions if r.role == "contradiction"]
    assert opposing.status == status
    assert [r.status for r in resolution.evidence_resolutions] == ([] if human_choice else [status])
