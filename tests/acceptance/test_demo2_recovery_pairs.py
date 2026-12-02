import asyncio

import pytest

from packages.contracts.harness_models import AgentControlLoopControlRequest
from scripts.experiments.demo2_recovery_pairs import (
    Analyst, CASES, FAULTY, OWNER, Planner, snapshot_metrics, trial,
)
from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog
from services.api.app.application.harness_runtime import HarnessRunStart, HarnessRuntime


@pytest.mark.asyncio
@pytest.mark.parametrize("arm", ["primary", "delegated_serial", "delegated"])
async def test_one_bad_response_has_bounded_input_reuse_and_preserves_all_deliveries(arm):
    catalog = BenchmarkWorkspaceCatalog()
    clean = await trial(arm, "clean", catalog)
    fault = await trial(arm, "json_once", catalog)
    assert clean["parent"]["status"] == fault["parent"]["status"] == "completed"
    assert set(clean["parent"]["accepted_units"]) == set(fault["parent"]["accepted_units"]) == set(CASES)
    assert clean["injected"] == 0 and fault["injected"] == 1
    assert fault["parent"]["budget_calls"] == clean["parent"]["budget_calls"] + 1
    assert sum(len(c["sources"]) for c in fault["parent_calls"]) == (6 if arm == "primary" else 4)


@pytest.mark.asyncio
@pytest.mark.parametrize("arm", ["primary", "delegated_serial", "delegated"])
async def test_local_continuation_does_not_reopen_successful_siblings(arm):
    r = await trial(arm, "unlocatable", BenchmarkWorkspaceCatalog())
    assert r["parent"]["status"] == "waiting_input"
    assert set(r["parent"]["accepted_units"]) == set(CASES) - {FAULTY}
    assert r["same_task"] and r["parent_unchanged"] and r["based_on_version"]
    assert r["child_scope"] == r["target_scope"] and len(r["child_scope"]) == 1
    assert [c["sources"] for c in r["child_calls"]] == [r["child_scope"]]
    assert r["child"]["status"] == "completed" and r["child"]["accepted_units"] == [FAULTY]


@pytest.mark.asyncio
async def test_stop_accepted_after_partial_merge_before_auto_dispatcher_exit():
    class HeldExit(HarnessRuntime):
        async def _execute_automatic_worker_waves(self, owner_id, run_id):
            await super()._execute_automatic_worker_waves(owner_id, run_id)
            merged.set()
            await release.wait()

    merged, release = asyncio.Event(), asyncio.Event()
    analyst = Analyst("delegated", "unlocatable")
    runtime = HeldExit(BenchmarkWorkspaceCatalog(), Planner("delegated"), analyst)
    try:
        start = await runtime.start(OWNER, HarnessRunStart(instruction="核对办公三项来源", idempotency_key="qa-stop-safe-point",
            output_preference="analysis_only", execution_policy="automatic_readonly"))
        await asyncio.wait_for(merged.wait(), 10)
        run = await runtime.get(OWNER, start.run.run_id)
        job = runtime._tasks[run.run_id]
        assert run.status == "waiting_input" and not job.done()
        accepted = await runtime.control(OWNER, run.run_id, AgentControlLoopControlRequest(command="stop",
            expected_version=run.version, idempotency_key="qa-stop-before-exit"))
        assert accepted.run.control_state == "stop_requested"
        calls = list(analyst.calls)
        release.set()
        await asyncio.wait_for(job, 10)
        end = await runtime.get(OWNER, run.run_id)
        assert end.status == "stopped" and end.control_state == "stopped"
        assert end.control_events[-1].status == "applied"
        assert set(snapshot_metrics(end)["accepted_units"]) == set(CASES) - {FAULTY}
        assert analyst.calls == calls
    finally:
        release.set()
        await runtime.close()
