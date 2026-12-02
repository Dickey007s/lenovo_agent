import type { HarnessRun } from "./harness-workbench";
import { projectTaskResponsibility } from "./task-responsibility";

// Admission is a plan; only model and contribution receipts establish execution.
export function todoSummary(run: HarnessRun) {
  const division = projectTaskResponsibility(run);
  const scopeBlocked = run.execution_policy === "automatic_readonly" && run.status === "waiting_input"
    && run.events?.at(-1)?.eventName === "automatic_scope_blocked";
  const mode = run.topology_admission?.mode;
  const returned = run.worker_runs.filter(worker => worker.model_called).length;
  const adopted = run.worker_runs.filter(worker => worker.model_called && worker.output_used).length;
  const running = run.work_units.filter(unit => unit.state === "running").length;
  const reserved = run.work_units.filter(unit => unit.state === "reserved").length;
  const promotion = run.adaptive_reviews?.find(review => review.origin === "single_agent" && review.status === "expanded" && review.added_branch_ids.length > 0);
  const routing = promotion ? `单 Agent 起步 · 已追加 ${promotion.added_branch_ids.length} 项核对`
    : mode === "adaptive_readonly_workers" ? "允许只读委派"
    : mode === "single_controller" ? "单主控"
    : mode === "fixed_workflow" ? "固定流程" : "尚无分工记录";
  const analysis = run.analysis_receipt;
  const execution = scopeBlocked ? "本轮分析未启动"
    : run.simulated ? "模拟运行 · 不计真实模型回执"
    : returned ? `${returned} 条工作调用回执 · ${adopted} 条已采用`
    : analysis?.called ? (analysis.output_used ? "分析已调用 · 结果已采用" : "分析已调用 · 结果未采用")
    : running || reserved ? [running ? `${running} 个工作包处理中` : "", reserved ? `${reserved} 个工作包已预留` : ""].filter(Boolean).join(" · ")
    : "尚无分析调用回执";
  const repair = division.agent.some(item => item.kind === "repair")
    ? run.rounds.at(-1)?.next_step?.recovery_kind === "source_location"
      ? "这一步的引用未能定位到原文，已有核对结果保留。"
      : "这一步的模型结果未通过结构校验，已有核对结果保留。"
    : null;
  const concerns = [
    ...(scopeBlocked ? ["本轮只允许自动读资料。计划含人工判断或写入要求，未启动本轮分析。"] : []),
    ...(division.businessBlocked ? ["业务条件未通过"] : []),
    ...division.human.map(item => item.title),
    ...division.agent.filter(item => !["queued", "planning", "analyzing", "running"].includes(run.status)).map(item => item.title),
  ];
  const complete = run.status === "completed" && concerns.length === 0 && division.system.length > 0;
  const status = run.status === "failed" ? "执行失败" : run.status === "stopped" ? "已停止"
    : scopeBlocked ? "超出只读范围"
    : concerns.length ? "仍有未完成项" : complete ? "分析已完成"
    : run.status === "completed" ? "暂无可交付分析" : run.status === "waiting_input" ? "执行受阻" : run.control_state === "paused" ? "已暂停" : "执行中";
  const shownBranches = new Set<string>();
  const preview = division.system.filter(item => {
    const branches = item.finding?.affected_branch_ids ?? [];
    if (branches.every(id => shownBranches.has(id))) return false;
    branches.forEach(id => shownBranches.add(id));
    return true;
  }).slice(0, 3);
  return { routing, execution, returned, adopted, repair, complete, status, concerns, findings: division.system, preview };
}
