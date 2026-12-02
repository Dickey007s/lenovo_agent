"use client";

import { useEffect, useState } from "react";
import {
  IconCheck,
  IconCpu,
  IconEye,
  IconFileAnalytics,
  IconGitBranch,
  IconLayersIntersect,
  IconLoader2,
  IconPlayerStop,
  IconRobot,
  IconShieldCheck,
  IconSparkles,
  IconX,
} from "@tabler/icons-react";
import "./cmav-visualizer.css";

export type CmavTaskProfile = {
  file_count: number;
  file_types: string[];
  formulas: number;
  charts: number;
  slides: number;
  transitions: number;
  paragraphs: number;
  tables: number;
  media_count: number;
  has_vba: boolean;
};

export type CmavTaskPreview = {
  task_id: string;
  title: string;
  file_type: string;
  domain: string;
  labor_hours: number;
  instruction: string;
  input_profile: CmavTaskProfile;
  input_files: { name: string; size: number; url: string }[];
};

export type CmavWorkerStep = {
  turn: number;
  rc?: number | null;
  done_flag?: boolean;
  out_files?: string[];
  alarms?: string[];
  tokens_total?: number;
  error?: string | null;
};

export type CmavWorkerState = {
  calls_used: number;
  max_calls: number;
  done_flag: boolean;
  tokens: number;
  out_files: string[];
  alarms: string[];
  steps?: CmavWorkerStep[];
};

export type CmavInvariantCheck = {
  code: string;
  label: string;
  passed: boolean;
  detail: string;
};

export type CmavRunSnapshot = {
  run_id: string;
  task_id: string;
  title: string;
  file_type: string;
  labor_hours: number;
  status: "running" | "completed" | "failed" | "stopped";
  stage: string;
  current_activity?: string;
  decision: "single_fast_path" | "escalate_multi_agent" | null;
  decision_reason: string;
  routing_tradeoff?: {
    phase: string;
    active_agent_count: number;
    headline: string;
    rationale: string;
  };
  decision_variables: {
    input_profile?: CmavTaskProfile;
    ooxml_diff?: {
      input: CmavTaskProfile;
      worker_a_out: CmavTaskProfile;
      alarms: string[];
    } | null;
    worker_a?: CmavWorkerState | null;
    worker_b?: CmavWorkerState | null;
    invariant_gate?: {
      gate_version: string;
      checked_count: number;
      violation_count: number;
      decision: "single_fast_path" | "escalate_multi_agent";
      decision_label: string;
      summary: string;
      checks: CmavInvariantCheck[];
    } | null;
    semantic_diff_highlights?: string[];
    judge?: {
      winner?: string;
      reason?: string;
    } | null;
  };
  total_tokens: number;
  elapsed_ms: number;
  output_files: { name: string; url: string }[];
};

type NodeId =
  | "intake"
  | "worker_a"
  | "invariant_gate"
  | "fast_deliver"
  | "worker_b"
  | "semantic_diff"
  | "visual_judge";

type NodeVisualState = "idle" | "running" | "done" | "escalated" | "bypassed" | "failed" | "stopped";

const STAGE_INDEX: Record<string, number> = {
  intake: 0,
  worker_a: 1,
  invariant_gate: 2,
  worker_b: 3,
  semantic_diff: 4,
  visual_judge: 5,
  deliver: 6,
};

function shortCheckTag(code: string): string {
  if (code.includes("01")) return "F01 交付";
  if (code.includes("02")) return "F02 保真";
  if (code.includes("03")) return "F03 收敛";
  return code;
}

function defaultFocusForRun(run: CmavRunSnapshot | null): NodeId {
  if (!run) return "intake";
  if (run.status === "running") {
    if (run.stage === "worker_b") return "worker_b";
    if (run.stage === "semantic_diff") return "semantic_diff";
    if (run.stage === "visual_judge") return "visual_judge";
    if (run.stage === "invariant_gate") return "invariant_gate";
    if (run.stage === "worker_a") return "worker_a";
    return "intake";
  }
  if (run.decision === "escalate_multi_agent") return "visual_judge";
  if (run.decision === "single_fast_path") return "invariant_gate";
  return "worker_a";
}

function statusPillText(state: NodeVisualState): string {
  switch (state) {
    case "running":
      return "计算中";
    case "done":
      return "已完成";
    case "escalated":
      return "已触发升级";
    case "bypassed":
      return "已跳过（省算力）";
    case "failed":
      return "异常";
    case "stopped":
      return "已中断";
    default:
      return "待执行";
  }
}

export function CmavVisualizer({
  task,
  run,
  onInterrupt,
}: {
  task: CmavTaskPreview | null;
  run: CmavRunSnapshot | null;
  onInterrupt?: () => void;
}) {
  const [selectedNode, setSelectedNode] = useState<NodeId>(() => defaultFocusForRun(run));

  useEffect(() => {
    setSelectedNode(defaultFocusForRun(run));
  }, [run?.run_id, run?.stage, run?.decision, run?.status]);

  const title = run?.title ?? task?.title ?? "OfficeVal 文档任务";
  const vars = run?.decision_variables;
  const inProf = vars?.input_profile ?? task?.input_profile;
  const wa = vars?.worker_a;
  const wb = vars?.worker_b;
  const gate = vars?.invariant_gate;
  const ooxmlDiff = vars?.ooxml_diff;
  const judge = vars?.judge;
  const semanticHighlights = vars?.semantic_diff_highlights ?? [];

  const decision = run?.decision ?? null;
  const isSingleFast = decision === "single_fast_path";
  const isEscalated = decision === "escalate_multi_agent";
  const curStageIdx = run ? (STAGE_INDEX[run.stage] ?? 0) : -1;

  function linearState(nodeStage: keyof typeof STAGE_INDEX): NodeVisualState {
    if (!run) return "idle";
    if (run.status === "completed") return "done";
    const targetIdx = STAGE_INDEX[nodeStage];
    if (run.status === "stopped") return targetIdx < curStageIdx ? "done" : "stopped";
    if (run.status === "failed") return targetIdx < curStageIdx ? "done" : targetIdx === curStageIdx ? "failed" : "idle";
    if (targetIdx < curStageIdx) return "done";
    if (targetIdx === curStageIdx) return "running";
    return "idle";
  }

  const intakeState = linearState("intake");
  const waState = linearState("worker_a");
  const gateState: NodeVisualState = !run
    ? "idle"
    : isEscalated && run.stage === "invariant_gate"
      ? "escalated"
      : linearState("invariant_gate");

  const fastState: NodeVisualState = !run
    ? "idle"
    : isSingleFast
      ? run.status === "completed" || run.stage === "deliver"
        ? "done"
        : "running"
      : isEscalated
        ? "bypassed"
        : "idle";

  const multiStageState = (nodeStage: "worker_b" | "semantic_diff" | "visual_judge"): NodeVisualState => {
    if (!run) return "idle";
    if (isSingleFast) return "bypassed";
    if (!isEscalated) return "idle";
    if (run.status === "completed") return "done";
    const targetIdx = STAGE_INDEX[nodeStage];
    if (run.status === "stopped") return targetIdx < curStageIdx ? "done" : "stopped";
    if (run.status === "failed") return targetIdx < curStageIdx ? "done" : targetIdx === curStageIdx ? "failed" : "idle";
    if (targetIdx < curStageIdx) return "done";
    if (targetIdx === curStageIdx) return "running";
    if (nodeStage === "semantic_diff" && run.stage === "worker_b") return "running";
    return "idle";
  };

  const wbState = multiStageState("worker_b");
  const diffState = multiStageState("semantic_diff");
  const judgeState = multiStageState("visual_judge");

  const activeAgents = run?.routing_tradeoff?.active_agent_count ?? (isEscalated ? 3 : 1);
  const agentSummaryPill = !run
    ? "待启动 · 默认先用 1 个 Agent 探测（门控按需扩至 3 个）"
    : isEscalated
      ? "当前激活：3 / 3 Agent（Agent 1 保真 + Agent 2 完整 + Agent 3 仲裁）"
      : isSingleFast
        ? "已收敛：1 / 3 Agent（单路快路径放行 · 跳过 Agent 2 与 Agent 3）"
        : "当前激活：1 / 3 Agent（先单路保真探测，待门控权衡）";

  const statusChip = !run
    ? "结构预览"
    : run.status === "running"
      ? "实时执行中"
      : run.status === "completed"
        ? "已完成"
        : run.status === "stopped"
          ? "已中断"
          : "执行失败";

  return (
    <section className="cmav-shell" aria-label="C-MAV v2.1 自适应单多 Agent 算法协同视图">
      {/* Header */}
      <div className="cmav-header">
        <div className="cmav-title-group">
          <div className="cmav-title-row">
            <IconGitBranch size={18} aria-hidden="true" />
            <h3>C-MAV v2.1 自适应单/多 Agent 协同架构 · {title}</h3>
          </div>
          <p className="cmav-subtitle">
            核心策略：先以 1 个保真优先 Agent 低成本试探，再由零参数 OOXML 不变量门控客观决定放行或扩编为 3-Agent 异质协同（点击任意模块查看实时变量与逐轮轨迹）。
          </p>
        </div>
        <div className="cmav-header-badges">
          <span className={`cmav-agent-count is-${isEscalated ? "multi" : "single"}`}>
            <IconRobot size={15} aria-hidden="true" />
            {agentSummaryPill}
          </span>
          <span className={`cmav-status-chip is-${run?.status ?? "preview"}`}>{statusChip}</span>
          {run?.status === "running" && onInterrupt && (
            <button type="button" className="cmav-stop-btn" onClick={onInterrupt}>
              <IconPlayerStop size={15} aria-hidden="true" />
              中断任务
            </button>
          )}
        </div>
      </div>

      {/* Main Architecture Topology Canvas (Two-Tier Responsive Flow) */}
      <div className="cmav-canvas">
        {/* Tier 1: Dual-Contract Input -> Agent 1 (Worker A) -> Zero-Param Invariant Gate */}
        <div className="cmav-stage1-row">
          {/* Column 1: Dual-Contract Input */}
          <button
            type="button"
            className={`cmav-node is-${intakeState}${selectedNode === "intake" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("intake")}
          >
            <div className="cmav-node-top">
              <span className="cmav-role-tag is-system">双契约输入</span>
              <em className={`cmav-state-dot is-${intakeState}`}>{statusPillText(intakeState)}</em>
            </div>
            <strong>原稿指纹 &amp; C⁺ / C⁻ 契约</strong>
            <p>解析 {inProf?.file_count ?? 1} 份文件 OOXML 结构边界，编译显式目标 C⁺ 与隐式保真 C⁻。</p>
            <div className="cmav-chip-row">
              {(inProf?.slides ?? 0) > 0 && <span>{inProf?.slides} 页 PPT</span>}
              {(inProf?.formulas ?? 0) > 0 && <span>{inProf?.formulas} 条公式</span>}
              {(inProf?.charts ?? 0) > 0 && <span>{inProf?.charts} 图表</span>}
              {(inProf?.tables ?? 0) > 0 && <span>{inProf?.tables} 表格</span>}
              {inProf?.has_vba && <span>VBA 宏</span>}
            </div>
          </button>

          <div className="cmav-arrow" aria-hidden="true">→</div>

          {/* Column 2: Agent 1 Worker A */}
          <button
            type="button"
            className={`cmav-node is-${waState}${selectedNode === "worker_a" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("worker_a")}
          >
            <div className="cmav-node-top">
              <span className="cmav-role-tag is-agent1">Agent 1 · 保真优先</span>
              <em className={`cmav-state-dot is-${waState}`}>
                {waState === "running" && <IconLoader2 className="cmav-spin" size={12} />}
                {statusPillText(waState)}
              </em>
            </div>
            <strong>Worker A · 原位微创探索</strong>
            <p>在原文件骨架上原地编辑并渲染自检，生成候选稿 Y_A（守护公式 / 图表 / VBA 不退化）。</p>
            <div className="cmav-mini-stats">
              <span>{wa ? `已执行 ${wa.calls_used} 轮` : "单路首轮探测"}</span>
              <span>{wa ? `${wa.tokens.toLocaleString()} tokens` : "等待启动"}</span>
            </div>
          </button>

          <div className="cmav-arrow" aria-hidden="true">→</div>

          {/* Column 3: Zero-Parameter Invariant Gate */}
          <button
            type="button"
            className={`cmav-node cmav-gate-node is-${gateState}${selectedNode === "invariant_gate" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("invariant_gate")}
          >
            <div className="cmav-node-top">
              <span className="cmav-role-tag is-gate">零 LLM 核心路由</span>
              <em className={`cmav-state-dot is-${gateState}`}>
                {gate ? `违背 v = ${gate.violation_count}` : statusPillText(gateState)}
              </em>
            </div>
            <strong>零参数不变量门控 v(Y_A)</strong>
            <p>零可调超参，纯物理规则校验 3 项硬不变量，客观决定放行还是升级。</p>
            <div className="cmav-invariant-pills">
              {gate ? (
                gate.checks.map((chk) => (
                  <span key={chk.code} className={chk.passed ? "is-ok" : "is-bad"}>
                    {chk.passed ? <IconCheck size={12} /> : <IconX size={12} />}
                    {shortCheckTag(chk.code)}
                  </span>
                ))
              ) : (
                <>
                  <span className="is-pending">F01 交付</span>
                  <span className="is-pending">F02 保真</span>
                  <span className="is-pending">F03 收敛</span>
                </>
              )}
            </div>
          </button>
        </div>

        {/* Horizontal Fork Divider Bar */}
        <div className="cmav-fork-bar" aria-hidden="true">
          <div className={`cmav-fork-branch is-upper${isSingleFast ? " is-hot" : isEscalated ? " is-dim" : ""}`}>
            ↓ 路径 A：v(Y_A) = 0 · 零违背单路直出
          </div>
          <div className={`cmav-fork-branch is-lower${isEscalated ? " is-hot" : isSingleFast ? " is-dim" : ""}`}>
            ↓ 路径 B：v(Y_A) ≥ 1 · 动态展开 3-Agent 异质核验
          </div>
        </div>

        {/* Tier 2: Two Explicit Routing Lanes */}
        <div className="cmav-lanes">
          {/* Upper Lane: Single Fast Path */}
          <button
            type="button"
            className={`cmav-lane-fast is-${fastState}${selectedNode === "fast_deliver" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("fast_deliver")}
          >
            <div className="cmav-lane-head">
              <span className="cmav-role-tag is-fast">路径 A · v(Y_A) = 0 单路快路径（仅 1 个 Agent）</span>
              <em className={`cmav-state-dot is-${fastState}`}>
                {isSingleFast ? "已放行交付" : isEscalated ? "未放行（已升级）" : "零违背时直接放行"}
              </em>
            </div>
            <div className="cmav-lane-fast-body">
              <strong>直接采用候选稿 Y_A → 最终交付 Y*</strong>
              <span>0 违背即停：无需启动 Worker B 与裁判，省去后续 2 个 Agent 算力与耗时。</span>
            </div>
          </button>

          {/* Lower Lane: 3-Agent Parallel Heterogeneity Zone */}
          <div
            className={`cmav-lane-multi is-${isEscalated ? "active" : isSingleFast ? "skipped" : "standby"}`}
          >
            <div className="cmav-lane-head">
              <span className="cmav-role-tag is-multi">
                路径 B · v(Y_A) ≥ 1 动态升级为 3-Agent 异质协同核验
              </span>
              <em className={`cmav-state-dot is-${isEscalated ? (run?.status === "completed" ? "done" : "running") : isSingleFast ? "bypassed" : "idle"}`}>
                {isEscalated
                  ? `3-Agent 协同中（活跃 ${activeAgents} 个）`
                  : isSingleFast
                    ? "已跳过（节省 2 个 Agent）"
                    : "命中异常时自动展开"}
              </em>
            </div>

            <div className="cmav-multi-flow">
              {/* Parallel Workers Track */}
              <div className="cmav-parallel-col">
                <button
                  type="button"
                  className={`cmav-subnode is-cand-a is-${isEscalated ? "done" : isSingleFast ? "bypassed" : "idle"}${selectedNode === "worker_a" ? " is-selected" : ""}`}
                  onClick={() => setSelectedNode("worker_a")}
                >
                  <div className="cmav-node-top">
                    <span className="cmav-role-tag is-agent1">Agent 1 候补稿</span>
                  </div>
                  <strong>Y_A（保真方案）</strong>
                  <small>纳入对称盲评池</small>
                </button>

                <button
                  type="button"
                  className={`cmav-subnode is-${wbState}${selectedNode === "worker_b" ? " is-selected" : ""}`}
                  onClick={() => setSelectedNode("worker_b")}
                >
                  <div className="cmav-node-top">
                    <span className="cmav-role-tag is-agent2">Agent 2 · 完整优先</span>
                    <em className={`cmav-state-dot is-${wbState}`}>
                      {wbState === "running" && <IconLoader2 className="cmav-spin" size={11} />}
                      {statusPillText(wbState)}
                    </em>
                  </div>
                  <strong>Worker B（独立重解 Y_B）</strong>
                  <small>{wb ? `已执行 ${wb.calls_used} 轮 · ${wb.tokens.toLocaleString()} tokens` : "独立沙箱补全 C+ 遗漏"}</small>
                </button>
              </div>

              <div className="cmav-mini-arrow" aria-hidden="true">⇉</div>

              {/* Zero-LLM Deep Semantic Diff */}
              <button
                type="button"
                className={`cmav-subnode is-${diffState}${selectedNode === "semantic_diff" ? " is-selected" : ""}`}
                onClick={() => setSelectedNode("semantic_diff")}
              >
                <div className="cmav-node-top">
                  <span className="cmav-role-tag is-system">零 LLM 取证</span>
                  <em className={`cmav-state-dot is-${diffState}`}>
                    {diffState === "running" && <IconLoader2 className="cmav-spin" size={11} />}
                    {statusPillText(diffState)}
                  </em>
                </div>
                <strong>Deep OOXML 差异引擎</strong>
                <small>对 [原稿, Y_A, Y_B] 定位差异页与公式改动</small>
              </button>

              <div className="cmav-mini-arrow" aria-hidden="true">→</div>

              {/* Agent 3 Visual Judge */}
              <button
                type="button"
                className={`cmav-subnode is-${judgeState}${selectedNode === "visual_judge" ? " is-selected" : ""}`}
                onClick={() => setSelectedNode("visual_judge")}
              >
                <div className="cmav-node-top">
                  <span className="cmav-role-tag is-agent3">Agent 3 · 仲裁 Agent</span>
                  <em className={`cmav-state-dot is-${judgeState}`}>
                    {judgeState === "running" && <IconLoader2 className="cmav-spin" size={11} />}
                    {judge ? `采纳 ${judge.winner ?? "A"}` : statusPillText(judgeState)}
                  </em>
                </div>
                <strong>Diff-Guided 视觉裁决 → Y*</strong>
                <small>{judge ? `胜出：Candidate ${judge.winner ?? "A"}` : "靶向渲染对比 + 单调修复交付"}</small>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Algorithm-Native Interactive Inspector */}
      <div className="cmav-inspector" aria-live="polite">
        <div className="cmav-inspector-tabs" role="tablist" aria-label="算法节点详情切换">
          {(
            [
              ["intake", "1. 双契约输入"],
              ["worker_a", "2. Agent 1 (Worker A)"],
              ["invariant_gate", "3. 零参数门控"],
              ["fast_deliver", "4a. 单路快路径"],
              ["worker_b", "4b. Agent 2 (Worker B)"],
              ["semantic_diff", "4c. Deep OOXML 差异"],
              ["visual_judge", "4d. Agent 3 视觉仲裁"],
            ] as [NodeId, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={selectedNode === id}
              className={`cmav-tab-btn${selectedNode === id ? " is-active" : ""}`}
              onClick={() => setSelectedNode(id)}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="cmav-inspector-body">
          {selectedNode === "intake" && (
            <div className="cmav-detail-grid">
              <div>
                <h4><IconFileAnalytics size={16} /> 双契约编译（C⁺ 目标 / C⁻ 保真）</h4>
                <p>
                  系统先以纯规则解析输入办公文档的 OOXML 骨架指纹（公式条数、图表数、幻灯片数、表格数、VBA 宏与媒体对象），将用户指令分解为「C⁺ 新增/修改需求」与「C⁻ 原有结构不可回退边界」。
                </p>
              </div>
              <div className="cmav-kv-box">
                <div><span>文件规模</span><b>{inProf?.file_count ?? 0} 份（{(inProf?.file_types ?? []).join(" / ") || task?.file_type}）</b></div>
                <div><span>公式 / 图表</span><b>{inProf?.formulas ?? 0} 公式 · {inProf?.charts ?? 0} 图表</b></div>
                <div><span>页面 / 表格</span><b>{inProf?.slides ?? 0} 页 PPT · {inProf?.paragraphs ?? 0} 段 / {inProf?.tables ?? 0} 表</b></div>
                <div><span>宏与媒体</span><b>{inProf?.has_vba ? "含 VBA 宏" : "无 VBA"} · {inProf?.media_count ?? 0} 媒体</b></div>
              </div>
            </div>
          )}

          {selectedNode === "worker_a" && (
            <WorkerInspector
              agentTitle="Agent 1 · Worker A（保真优先 In-Place Editor）"
              strategy="尽量在原始文件结构上精准增量修改（保留原模板、公式依赖、图表样式与 VBA 宏），生成首份产出后自动使用 LibreOffice 渲染视觉截图进行自检。"
              worker={wa}
              emptyText="点击「开始真实执行」后，此处将实时展示 Worker A 每一轮的模型调用、产出文件、结构告警与 Token 消耗。"
            />
          )}

          {selectedNode === "invariant_gate" && (
            <div className="cmav-detail-grid">
              <div>
                <h4><IconShieldCheck size={16} /> 零参数物理不变量门控（Zero-Hyperparameter Gate）</h4>
                <p>
                  区别于容易过拟合的连续权重打分器，门控层不调用 LLM、不含任何人工阈值参数，仅依据 3 条二进制物理不变量计算违背总数 v(Y_A)：
                  若 v = 0 则单路直接放行；若 v ≥ 1 则立即动态扩编 3-Agent 并行协同。
                </p>
                {ooxmlDiff && (
                  <p className="cmav-diff-inline">
                    OOXML 前后对照：公式 {ooxmlDiff.input.formulas}→{ooxmlDiff.worker_a_out.formulas} ·
                    幻灯片 {ooxmlDiff.input.slides}→{ooxmlDiff.worker_a_out.slides} ·
                    表格 {ooxmlDiff.input.tables}→{ooxmlDiff.worker_a_out.tables}
                  </p>
                )}
              </div>
              <div>
                {gate ? (
                  <ul className="cmav-gate-list">
                    {gate.checks.map((chk) => (
                      <li key={chk.code} className={chk.passed ? "is-pass" : "is-fail"}>
                        {chk.passed ? <IconCheck size={15} /> : <IconX size={15} />}
                        <span><b>{chk.label}</b>：{chk.detail}</span>
                      </li>
                    ))}
                    <li className="cmav-verdict-line">
                      <strong>裁决结果：{run?.decision_reason}</strong>
                    </li>
                  </ul>
                ) : (
                  <p className="cmav-muted">等待 Worker A 产出候选稿 Y_A 后，系统将立即执行 F01/F02/F03 零参数物理体检并在此显示路由判定。</p>
                )}
              </div>
            </div>
          )}

          {selectedNode === "fast_deliver" && (
            <div className="cmav-detail-grid">
              <div>
                <h4><IconSparkles size={16} /> 单 Agent 快路径交付（Single Fast-Path）</h4>
                <p>
                  当零参数不变量门控测得 0 违背（v(Y_A) = 0），表明单一保真 Agent 已经健康完成交付且未破坏原有复杂结构。系统立即锁定 Y* = Y_A 交付，避免无谓拉起 Worker B 和仲裁裁判。
                </p>
              </div>
              <div className="cmav-kv-box">
                <div><span>当前路径状态</span><b>{isSingleFast ? "已通过单路快路径交付" : isEscalated ? "未走快路径（已动态升级至 3-Agent）" : "待门控检查后决定"}</b></div>
                <div><span>节省资源</span><b>{isSingleFast ? "省去 Worker B 与 Visual Judge（仅 1 个 Agent）" : "若 v=0 可节省约 34% 平均算力"}</b></div>
                <div><span>最终交付文件</span><b>{run?.output_files.map((f) => f.name).join("、") || "待生成"}</b></div>
              </div>
            </div>
          )}

          {selectedNode === "worker_b" && (
            <WorkerInspector
              agentTitle="Agent 2 · Worker B（完整优先 Completeness-First Solver）"
              strategy="仅在触发多 Agent 升级时由独立沙箱启动。与保守的 Worker A 形成认知异质互补，面向复杂重建、批量内容填充与全量 C+ 目标重解，生成独立候选稿 Y_B。"
              worker={wb}
              emptyText={
                isSingleFast
                  ? "本次任务已由零参数门控在单路快路径直接放行（v=0），未激活 Worker B，成功节省多 Agent 算力。"
                  : "当零参数门控检出违背（v ≥ 1）或开启 Stage 3 对照核验时，此处将实时流式展示 Worker B 的独立求解轨迹。"
              }
            />
          )}

          {selectedNode === "semantic_diff" && (
            <div className="cmav-detail-grid">
              <div>
                <h4><IconLayersIntersect size={16} /> 零 LLM Deep OOXML 语义差异引擎</h4>
                <p>
                  不依赖高噪声的自由文本描述，而是纯代码深入解析 [原稿] vs [Y_A] vs [Y_B] 的 XML 节点树（精准到哪一页幻灯片重排、哪条公式单元变更、哪张表格增删），生成靶向渲染计划供视觉仲裁。
                </p>
              </div>
              <div>
                {semanticHighlights.length > 0 ? (
                  <ul className="cmav-diff-list">
                    {semanticHighlights.map((line, i) => (
                      <li key={i}>{line}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="cmav-muted">
                    {isSingleFast
                      ? "单路放行未进入双候选差异阶段。"
                      : "进入 Stage 3 多 Agent 路径后，此处将输出两份候选稿在页码/公式/表格维度的精准结构差。"}
                  </p>
                )}
              </div>
            </div>
          )}

          {selectedNode === "visual_judge" && (
            <div className="cmav-detail-grid">
              <div>
                <h4><IconEye size={16} /> Agent 3 · Diff-Guided 视觉对称仲裁与单调交付</h4>
                <p>
                  仅针对 Semantic Diff 锁定的靶向变更页渲染前后对比图，由独立仲裁 Agent 对 [原稿] vs [Y_A] vs [Y_B] 进行去位置偏置的对称评审，结合可验证结构不变量裁定最优版本，并经单调保障合入最终交付 Y*。
                </p>
              </div>
              <div className="cmav-kv-box">
                <div><span>仲裁胜出方案</span><b>{judge ? `Candidate ${judge.winner ?? "A"}` : isSingleFast ? "无需仲裁（单路直出）" : "等待渲染与仲裁"}</b></div>
                <div><span>裁决依据摘要</span><b>{judge?.reason || "进入 Stage 3 后生成图文对称裁决理由"}</b></div>
                <div><span>总算力与耗时</span><b>{run ? `${run.total_tokens.toLocaleString()} tokens · ${(run.elapsed_ms / 1000).toFixed(1)}s` : "待运行"}</b></div>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function WorkerInspector({
  agentTitle,
  strategy,
  worker,
  emptyText,
}: {
  agentTitle: string;
  strategy: string;
  worker?: CmavWorkerState | null;
  emptyText: string;
}) {
  const steps = worker?.steps ?? [];
  return (
    <div className="cmav-detail-grid">
      <div>
        <h4><IconCpu size={16} /> {agentTitle}</h4>
        <p>{strategy}</p>
        {worker && (
          <div className="cmav-kv-inline">
            <span>已执行 <b>{worker.calls_used}</b> 轮</span>
            <span>消耗 <b>{worker.tokens.toLocaleString()}</b> tokens</span>
            <span>主动收敛：<b>{worker.done_flag ? "是" : "否"}</b></span>
            <span>产出：<b>{worker.out_files.join("、") || "生成中"}</b></span>
          </div>
        )}
      </div>
      <div>
        {steps.length > 0 ? (
          <div className="cmav-steps-wrap">
            <table className="cmav-steps-table">
              <thead>
                <tr>
                  <th>轮次</th>
                  <th>沙箱产出</th>
                  <th>结构告警</th>
                  <th>累计 Token</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {steps.map((s) => (
                  <tr key={s.turn}>
                    <td>第 {s.turn} 轮</td>
                    <td>{s.out_files?.length ? s.out_files.join(", ") : "探索中"}</td>
                    <td>{s.alarms?.length ? `${s.alarms.length} 项告警` : "无告警"}</td>
                    <td>{(s.tokens_total ?? 0).toLocaleString()}</td>
                    <td>{s.error ? `异常` : s.done_flag ? "声明收敛" : "推进中"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="cmav-muted">{emptyText}</p>
        )}
      </div>
    </div>
  );
}
