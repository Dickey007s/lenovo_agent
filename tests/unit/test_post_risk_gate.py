"""Unit and closed-loop Demo 2 runtime tests for the Zero-Hyperparameter Invariant Gate."""

from __future__ import annotations

import asyncio
from pathlib import Path
import time
from types import SimpleNamespace
import zipfile

import pytest

from services.api.app.application.collaboration_review import DependencyAssessment
from services.api.app.application.harness_runtime import (
    HarnessPlan,
    HarnessPlanCandidate,
    HarnessPlanCandidateUnit,
    HarnessPlanUnit,
    HarnessRunStart,
    HarnessRuntime,
)
from services.api.app.application.post_risk_gate import (
    evaluate_ooxml_preservation_risk,
    evaluate_run_post_risk,
)
from services.api.app.application.readonly_workers import ReadonlyWorkerContribution
from services.api.app.application.topology_admission import admit_topology


def _make_ooxml(path: Path, parts: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in parts.items():
            zf.writestr(name, content)


def test_run_invariant_gate_fast_path_when_all_invariants_pass() -> None:
    plan = HarnessPlan(
        summary="两份独立来源核对",
        selection_reason="服务端验证",
        units=[
            HarnessPlanUnit(
                unit_id="u1",
                title="核对一",
                objective="核对第一份资料",
                input_file_refs=["forte-1111111111111111"],
                tool="file.read",
            ),
            HarnessPlanUnit(
                unit_id="u2",
                title="核对二",
                objective="核对第二份资料",
                input_file_refs=["forte-2222222222222222"],
                tool="file.read",
            ),
        ],
    )
    admission = admit_topology(plan, remaining_model_calls=8, remaining_time_seconds=120)
    worker = ReadonlyWorkerContribution(
        worker_run_id="w1",
        branch_id="b1",
        outcome="adopted",
        summary="已核对原文并绑定锚点。",
        source_file_refs=("forte-1111111111111111",),
        evidence_anchors=("anchor-1",),
        model_called=True,
        output_used=True,
    )
    snapshot = SimpleNamespace(
        topology_admission=admission,
        worker_runs=[worker],
        contributions=[],
        plan=plan,
        status="completed",
        narrative_reconciliation=None,
    )
    assessment = evaluate_run_post_risk(snapshot)
    assert assessment is not None
    assert assessment.gate_version == "invariant-gate.v1"
    assert assessment.checked_count == 4
    assert assessment.violation_count == 0
    assert assessment.violated_checks == ()
    assert assessment.decision == "single_fast_path"
    assert assessment.evidence_basis == "server_facts"


def test_run_invariant_gate_escalates_on_failed_worker_or_conflict() -> None:
    plan = HarnessPlan(
        summary="跨部门核对",
        selection_reason="服务端验证",
        units=[
            HarnessPlanUnit(
                unit_id="u1",
                title="核对一",
                objective="核对第一份资料",
                input_file_refs=["forte-1111111111111111"],
                tool="file.read",
            ),
        ],
    )
    admission = admit_topology(plan, remaining_model_calls=8, remaining_time_seconds=120)
    failed_worker = ReadonlyWorkerContribution(
        worker_run_id="w1",
        branch_id="b1",
        outcome="rejected",
        summary="缺少可定位原文引用。",
        source_file_refs=("forte-1111111111111111",),
        model_called=True,
        output_used=False,
    )
    snap_reject = SimpleNamespace(
        topology_admission=admission,
        worker_runs=[failed_worker],
        contributions=[],
        plan=plan,
        status="waiting_input",
        narrative_reconciliation=None,
    )
    res_reject = evaluate_run_post_risk(snap_reject)
    assert res_reject is not None
    assert res_reject.decision == "escalate_multi_agent"
    assert res_reject.violation_count == 1
    assert [c.code for c in res_reject.violated_checks] == ["I01_WORKER_ADOPTION"]

    conflict_worker = ReadonlyWorkerContribution(
        worker_run_id="w2",
        branch_id="b2",
        outcome="adopted",
        summary="发现前序口径与原文冲突。",
        source_file_refs=("forte-1111111111111111",),
        evidence_anchors=("anchor-1",),
        model_called=True,
        output_used=True,
        dependency_assessments=(
            DependencyAssessment(
                contribution_id="c1",
                verdict="conflict",
                explanation="前序金额与原文表格不一致。",
            ),
        ),
    )
    snap_conflict = SimpleNamespace(
        topology_admission=admission,
        worker_runs=[conflict_worker],
        contributions=[],
        plan=plan,
        status="completed",
        narrative_reconciliation=None,
    )
    res_conflict = evaluate_run_post_risk(snap_conflict)
    assert res_conflict is not None
    assert res_conflict.decision == "escalate_multi_agent"
    assert [c.code for c in res_conflict.violated_checks] == ["I02_DEPENDENCY_CONSISTENCY"]


def test_run_invariant_gate_returns_none_before_admission_or_receipts() -> None:
    empty_snap = SimpleNamespace(
        topology_admission=None,
        worker_runs=[],
        contributions=[],
        plan=None,
        status="queued",
        narrative_reconciliation=None,
    )
    assert evaluate_run_post_risk(empty_snap) is None


def test_ooxml_zero_param_invariant_gate_detects_empty_corrupt_formula_loss_and_convergence(
    tmp_path: Path,
) -> None:
    in_dir = tmp_path / "in"
    out_empty = tmp_path / "out_empty"
    out_clean = tmp_path / "out_clean"
    out_wiped = tmp_path / "out_wiped"
    out_corrupt = tmp_path / "out_corrupt"
    for d in (in_dir, out_empty, out_clean, out_wiped, out_corrupt):
        d.mkdir()

    sheet_with_formulas = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        + b"".join(
            f'<row r="{i}"><c r="A{i}"><f>SUM(B{i}:C{i})</f></c></row>'.encode() for i in range(1, 8)
        )
        + b"</sheetData></worksheet>"
    )
    sheet_no_formulas = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        b'<row r="1"><c r="A1"><v>42</v></c></row></sheetData></worksheet>'
    )
    _make_ooxml(in_dir / "report.xlsx", {"xl/worksheets/sheet1.xml": sheet_with_formulas})
    _make_ooxml(out_clean / "report.xlsx", {"xl/worksheets/sheet1.xml": sheet_with_formulas})
    _make_ooxml(out_wiped / "report.xlsx", {"xl/worksheets/sheet1.xml": sheet_no_formulas})
    (out_corrupt / "report.xlsx").write_bytes(b"not-a-valid-zip")

    r_empty = evaluate_ooxml_preservation_risk(in_dir, out_empty)
    assert r_empty.decision == "escalate_multi_agent"
    assert r_empty.violation_count == 1
    assert [c.code for c in r_empty.violated_checks] == ["F01_DELIVERABLE_VALID"]

    r_clean = evaluate_ooxml_preservation_risk(in_dir, out_clean)
    assert r_clean.decision == "single_fast_path"
    assert r_clean.violation_count == 0
    assert r_clean.checked_count == 3

    r_clean_exhausted = evaluate_ooxml_preservation_risk(in_dir, out_clean, budget_exhausted=True)
    assert r_clean_exhausted.decision == "escalate_multi_agent"
    assert [c.code for c in r_clean_exhausted.violated_checks] == ["F03_EXECUTION_CONVERGED"]

    r_two_inv = evaluate_ooxml_preservation_risk(
        in_dir, out_clean, budget_exhausted=True, include_convergence=False
    )
    assert r_two_inv.checked_count == 2
    assert r_two_inv.decision == "single_fast_path"

    r_wiped = evaluate_ooxml_preservation_risk(in_dir, out_wiped)
    assert r_wiped.decision == "escalate_multi_agent"
    assert [c.code for c in r_wiped.violated_checks] == ["F02_STRUCTURE_PRESERVED"]

    r_corrupt = evaluate_ooxml_preservation_risk(in_dir, out_corrupt)
    assert r_corrupt.decision == "escalate_multi_agent"
    assert [c.code for c in r_corrupt.violated_checks] == ["F01_DELIVERABLE_VALID"]


@pytest.mark.asyncio
async def test_harness_runtime_public_snapshot_projects_invariant_gate() -> None:
    from tests.unit.test_demo2_runtime import _cross_function_catalog
    from tests.unit.test_harness_runtime import FakeAnalyst

    class TwoUnitPlanner:
        model = "deepseek-v4.1-flash"

        async def plan(self, *, scenario, files):
            refs = [str(item["file_ref"]) for item in files[:2]]
            return HarnessPlanCandidate(
                summary="两份跨部门只读核对",
                selection_reason="服务端校验",
                units=[
                    HarnessPlanCandidateUnit(
                        unit_id="u1",
                        title="核对销售资料",
                        objective="核对销售部门事实",
                        input_file_refs=[refs[0]],
                        tool="file.read",
                    ),
                    HarnessPlanCandidateUnit(
                        unit_id="u2",
                        title="核对工程资料",
                        objective="核对工程部门事实",
                        input_file_refs=[refs[1]],
                        tool="file.read",
                    ),
                ],
            )

    runtime = HarnessRuntime(_cross_function_catalog(), TwoUnitPlanner(), FakeAnalyst())
    try:
        started = await runtime.start(
            "alice",
            HarnessRunStart(
                idempotency_key="post-risk-proj-0001",
                instruction="跨部门核对两份办公资料",
                loop={"max_rounds": 2, "max_files_per_round": 2, "max_model_calls": 8, "deadline_seconds": 120},
            ),
        )
        deadline = time.monotonic() + 3
        waiting = None
        while time.monotonic() < deadline:
            candidate = await runtime.get("alice", started.run.run_id)
            if candidate.status == "waiting_input" and candidate.topology_admission is not None:
                waiting = candidate
                break
            await asyncio.sleep(0.01)
        assert waiting is not None
        public = runtime.public_snapshot(waiting)
        assert public.topology_admission is not None
        assert public.topology_admission.mode == "adaptive_readonly_workers"
        assert public.post_risk_assessment is not None
        assert public.post_risk_assessment.gate_version == "invariant-gate.v1"
        assert public.post_risk_assessment.violation_count == 0
        assert public.post_risk_assessment.decision == "single_fast_path"
    finally:
        await runtime.close()


@pytest.mark.asyncio
async def test_live_invariant_gate_fast_path_skips_llm_review_and_saves_call() -> None:
    """Closed-loop Demo 2 test: 0 violations -> fast-path skips extra LLM review call."""
    from tests.acceptance.test_adaptive_progress import AdaptivePlanner
    from tests.acceptance.test_demo1_demo2_fixed_scenarios import _ten_file_cross_function_catalog
    from tests.acceptance.test_demo12_output_and_dependencies import ContextAnalyst

    class SingleTodoPlanner(AdaptivePlanner):
        async def plan(self, **kwargs):
            plan = await super().plan(**kwargs)
            return plan.model_copy(update={"units": plan.units[:1]})

    planner = SingleTodoPlanner("add")
    analyst = ContextAnalyst()
    runtime = HarnessRuntime(_ten_file_cross_function_catalog(), planner, analyst)
    try:
        started = await runtime.start(
            "adaptive",
            HarnessRunStart(
                idempotency_key="inv-gate-fast-0001",
                instruction="核对单条会议待办事项",
                output_preference="analysis_only",
                execution_policy="automatic_readonly",
                escalation_gate="invariant_gate",
                loop={"max_rounds": 3, "max_files_per_round": 8, "max_model_calls": 8, "deadline_seconds": 120},
            ),
        )
        await runtime._tasks[started.run.run_id]
        final = await runtime.get("adaptive", started.run.run_id)
        assert final.status == "completed"
        assert len(final.worker_runs) == 1
        assert final.topology_admission is not None
        assert final.topology_admission.mode == "single_controller"
        # Fast-path MUST skip the extra review_progress LLM call completely
        assert planner.contexts == []
        assert final.adaptive_reviews == []
        assert final.budget.model_calls_used == 2  # 1 plan + 1 worker (saved 1 review call)
        fast_events = [e for e in final.events if e.event_name == "invariant_gate_fast_path"]
        assert len(fast_events) == 1
        assert fast_events[0].details["violation_count"] == 0
        assert fast_events[0].details["llm_calls_saved"] == 1
        public = runtime.public_snapshot(final)
        assert public.post_risk_assessment is not None
        assert public.post_risk_assessment.decision == "single_fast_path"
        assert public.post_risk_assessment.violation_count == 0
    finally:
        await runtime.close()


@pytest.mark.asyncio
async def test_live_invariant_gate_escalates_when_wave_has_invariant_violation() -> None:
    """Closed-loop Demo 2 test: >=1 violation -> invariant gate triggers live multi-agent escalation."""
    from tests.acceptance.test_adaptive_progress import AdaptivePlanner
    from tests.acceptance.test_demo1_demo2_fixed_scenarios import _ten_file_cross_function_catalog
    from tests.acceptance.test_demo12_output_and_dependencies import ContextAnalyst

    class FailingSecondBranchAnalyst(ContextAnalyst):
        def __init__(self) -> None:
            super().__init__()
            self._seen = 0

        async def analyze(self, *, instruction, plan, files, **kwargs):
            self._seen += 1
            # Fail the second root unit so Wave 1 has adopted + failed branches -> I01 violation!
            if self._seen == 2:
                raise RuntimeError("simulated worker branch failure for invariant escalation test")
            return await super().analyze(instruction=instruction, plan=plan, files=files, **kwargs)

    planner = AdaptivePlanner("add")
    analyst = FailingSecondBranchAnalyst()
    runtime = HarnessRuntime(_ten_file_cross_function_catalog(), planner, analyst)
    try:
        started = await runtime.start(
            "adaptive",
            HarnessRunStart(
                idempotency_key="inv-gate-esc-0001",
                instruction="跨部门核对会议待办并复核异常",
                output_preference="analysis_only",
                execution_policy="automatic_readonly",
                escalation_gate="invariant_gate",
                loop={"max_rounds": 3, "max_files_per_round": 8, "max_model_calls": 10, "deadline_seconds": 120},
            ),
        )
        await runtime._tasks[started.run.run_id]
        final = await runtime.get("adaptive", started.run.run_id)
        esc_events = [e for e in final.events if e.event_name == "invariant_gate_escalated"]
        assert len(esc_events) >= 1
        assert esc_events[0].details["violation_count"] >= 1
        assert "I01_WORKER_ADOPTION" in esc_events[0].details["violated_codes"]
        # Escalation MUST have invoked planner.review_progress with exact invariant_violations
        assert len(planner.contexts) >= 1
        assert any(v["code"] == "I01_WORKER_ADOPTION" for v in planner.contexts[0]["invariant_violations"])
        assert len(final.adaptive_reviews) >= 1
        assert final.adaptive_reviews[0].status == "expanded"
        public = runtime.public_snapshot(final)
        assert public.post_risk_assessment is not None
        assert public.post_risk_assessment.decision == "escalate_multi_agent"
        assert public.post_risk_assessment.violation_count >= 1
    finally:
        await runtime.close()


def test_officeval_showcase_payload_serves_verified_cases() -> None:
    from services.api.app.application.officeval_showcase import (
        build_officeval_showcase,
        resolve_showcase_download,
        resolve_showcase_image,
    )

    payload = build_officeval_showcase()
    assert payload["benchmark_summary"]["model"] == "deepseek-v4.1-flash"
    assert payload["benchmark_summary"]["zero_param_equal"] == 42.41
    cases = payload["cases"]
    assert len(cases) == 5
    by_id = {c["task_id"]: c for c in cases}
    assert by_id["officeval_090"]["invariant_gate"]["decision"] == "single_fast_path"
    assert by_id["officeval_070"]["invariant_gate"]["decision"] == "single_fast_path"
    assert by_id["officeval_042"]["invariant_gate"]["decision"] == "escalate_multi_agent"
    assert by_id["officeval_036"]["invariant_gate"]["decision"] == "escalate_multi_agent"
    assert resolve_showcase_image("officeval_070", "orig") is not None
    assert resolve_showcase_download("officeval_090", "input", "子表数据提取到汇总表.xlsx") is not None
    assert resolve_showcase_download("officeval_090", "input", "../secret.txt") is None

