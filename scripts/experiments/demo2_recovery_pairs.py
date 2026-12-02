"""Fault-injected paired recovery study: actual runtime/anchors, deterministic planner & analyst."""
import asyncio
import json
from datetime import datetime, timezone

from packages.contracts.harness_models import AgentControlLoopControlRequest
from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog
from services.api.app.application.execution_approach import ExecutionApproach
from services.api.app.application.harness_runtime import (
    HarnessEvidenceQuote, HarnessFinding, HarnessModelError, HarnessPlanCandidate,
    HarnessPlanCandidateUnit, HarnessRunStart, HarnessRuntime, HarnessTaskResult,
)
from .replay_demo2_manifest_v2 import ROOT

CASES = {
    "bd": ("外卖商户BD岗位JD.docx", "岗位学历", "学历背景： 大专及以上学历（优秀者可放宽）。"),
    "ledger": ("2026往来明细.xlsx", "往来余额", "其他应收款\\其他应收往来 | 【绵阳长城发展融资担保有限公司】"),
    "onboard": ("3月20日-4月20日入职时间表.csv", "入职日期", "吴嘉木 | 4月07日 (周二)"),
}
FAULTY = "ledger"
ARMS = ("primary", "delegated_serial", "delegated")
FAULTS = ("clean", "json_once", "unlocatable")
OWNER = "qa-recovery-pairs"


class Planner:
    model = "controlled-recovery-planner"

    def __init__(self, arm):
        self.arm = arm

    async def plan(self, *, scenario, files, **_):
        available = {f["display_label"]: f["file_ref"] for f in files}
        units = [HarnessPlanCandidateUnit(unit_id=k, title=title, objective="摘录并核对"+title,
                     input_file_refs=[available[file]], tool="file.read")
                 for k, (file, title, _) in CASES.items() if file in available]
        primary = self.arm == "primary"
        return HarnessPlanCandidate(summary="核对三项办公来源", selection_reason="按冻结资料核对指定事实。",
            units=units, execution_approach=ExecutionApproach(mode="primary" if primary else "delegate",
                benefit="none" if primary else "parallel_depth", reason="对照试验固定模式。"))


class Analyst:
    model = "controlled-recovery-analyst"

    def __init__(self, arm, fault):
        self.serial = asyncio.Lock() if arm == "delegated_serial" else None
        self.fault = fault
        self.calls = []
        self.active = self.peak = self.fault_count = 0

    async def analyze(self, *, plan, files, **_):
        if self.serial is None:
            return await self._reply(plan, files)
        async with self.serial:
            return await self._reply(plan, files)

    async def _reply(self, plan, files):
        keys = [u.unit_id for u in plan.units]
        self.calls.append({"units":keys, "sources":[f["file_ref"] for f in files],
                           "preview_bytes":sum(len(json.dumps(f, ensure_ascii=False, sort_keys=True,
                               separators=(",", ":")).encode()) for f in files)})
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(0.01)
            if FAULTY in keys and self.fault == "json_once" and self.fault_count == 0:
                self.fault_count += 1
                raise HarnessModelError("controlled invalid JSON", called=True, failure_kind="invalid_json")
            findings = []
            for u in plan.units:
                key = u.unit_id
                _, title, quote = CASES[key]
                if key == FAULTY and self.fault == "unlocatable":
                    self.fault_count += 1
                    quote = "冻结资料中不存在的定位片段"
                ref, = u.input_file_refs
                findings.append(HarnessFinding(title=title, detail="核对指定原文。", plan_unit_id=key, file_refs=[ref],
                    evidence_quotes=[HarnessEvidenceQuote(file_ref=ref, label=title, role="observed", quote=quote)]))
            return HarnessTaskResult(summary="核对本次获准范围", findings=findings)
        finally:
            self.active -= 1


def snapshot_metrics(s):
    sourced = {f.plan_unit_id for v in s.artifact_versions for f in v.findings if f.evidence_anchors}
    return dict(status=s.status, mode=s.topology_admission.mode if s.topology_admission else None,
                accepted_units=sorted(sourced), versions=len(s.artifact_versions), budget_calls=s.budget.model_calls_used,
                branches={b.unit_id:b.status for b in s.branches}, gaps=len(s.rounds[-1].evidence_gaps) if s.rounds else 0)


async def settle(runtime, rid, *, terminal=False):
    deadline = asyncio.get_running_loop().time() + 30
    while True:
        s = await runtime.get(OWNER, rid)
        if s.status in {"completed", "stopped", "failed"}:
            return s
        if not terminal and s.status == "waiting_input" and s.artifact_versions and any(
                b.status == "waiting_input" for b in s.branches):
            return s
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError(f"{s.status}/{s.control_state}: {s.events[-1].event_name}")
        await asyncio.sleep(0.01)


async def trial(arm, fault, catalog):
    analyst = Analyst(arm, fault)
    runtime = HarnessRuntime(catalog, Planner(arm), analyst)
    try:
        initial = await runtime.start(OWNER, HarnessRunStart(instruction="将岗位学历、往来余额与入职日期汇总为一份只读办公核对清单。",
            output_preference="analysis_only", execution_policy="automatic_readonly", idempotency_key="qa-recovery-start",
            loop=dict(max_rounds=3, max_files_per_round=8, max_model_calls=12, deadline_seconds=600)))
        parent = await settle(runtime, initial.run.run_id)
        result = dict(arm=arm, fault=fault, parent=snapshot_metrics(parent), parent_calls=list(analyst.calls),
                      injected=analyst.fault_count, peak_analysts=analyst.peak, child=None)
        if fault == "unlocatable" and parent.status == "waiting_input":
            branch = next((b for b in parent.branches if b.unit_id == FAULTY and b.status != "completed"), None)
            if branch is None:
                return result
            await runtime.control(OWNER, parent.run_id, AgentControlLoopControlRequest(command="stop",
                expected_version=parent.version, idempotency_key="qa-explicit-stop"))
            parent = await settle(runtime, parent.run_id, terminal=True)
            before = parent.model_dump(mode="json")
            if parent.status != "stopped":
                return result
            analyst.fault = "clean"
            offset = len(analyst.calls)
            child = await runtime.continue_unfinished_task(OWNER, parent.run_id, branch.branch_id,
                idempotency_key="qa-continue-target", expected_version=parent.version, expected_task_version=parent.task_version)
            completed = await settle(runtime, child.run.run_id)
            result.update(child=snapshot_metrics(completed), child_calls=analyst.calls[offset:],
                          same_task=completed.task_id == parent.task_id and completed.parent_run_id == parent.run_id,
                          based_on_version=bool(parent.artifact_versions and
                              completed.base_artifact_version == parent.artifact_versions[-1].version),
                          parent_has_commit=parent.last_commit is not None,
                          based_on_parent=bool(parent.last_commit and completed.base_task_commit == parent.last_commit.commit_id),
                          parent_unchanged=(await runtime.get(OWNER, parent.run_id)).model_dump(mode="json")==before,
                          target_scope=sorted(branch.missing_file_refs or branch.input_file_refs),
                          child_scope=sorted(completed.recheck_file_refs))
        return result
    finally:
        await runtime.close()


async def run():
    catalog = BenchmarkWorkspaceCatalog()
    rows = []
    for fault in FAULTS:
        for arm in ARMS:
            r = await trial(arm, fault, catalog)
            rows.append(r)
            print(arm, fault, r["parent"], "=>",r["child"], flush=True)
    path = ROOT/"outputs/research"/("demo2-recovery-pairs-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    with path.open("x", encoding="utf-8") as f:
        json.dump(dict(real_provider=False, cases=list(CASES), target=FAULTY, rows=rows), f, ensure_ascii=False, indent=2)
    print(path)


if __name__ == "__main__":
    asyncio.run(run())
