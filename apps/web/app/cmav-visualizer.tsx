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

function defaultFocusForRun(run: CmavRunSnapshot | null): NodeId {
  if (!run) return "invariant_gate";
  if (run.stage === "worker_a") return "worker_a";
  if (run.stage === "invariant_gate") return "invariant_gate";
  if (run.stage === "worker_b") return "worker_b";
  if (run.stage === "semantic_diff") return "semantic_diff";
  if (run.stage === "visual_judge") return "visual_judge";
  if (run.decision === "escalate_multi_agent") return "visual_judge";
  if (run.decision === "single_fast_path") return "invariant_gate";
  return "intake";
}

function statusPillText(state: NodeVisualState): string {
  switch (state) {
    case "running":
      return "执行中";
    case "done":
      return "完成";
    case "escalated":
      return "触发升级";
    case "bypassed":
      return "跳过";
    case "failed":
      return "异常";
    case "stopped":
      return "中断";
    default:
      return "待命";
  }
}

function shortCheckTag(code: string): string {
  if (code === "F01") return "F01 交付";
  if (code === "F02") return "F02 保真";
  if (code === "F03") return "F03 收敛";
  return code;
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
  const agentPill = !run
    ? "默认 1 Agent 探测"
    : isEscalated
      ? `3 / 3 Agent 协同`
      : isSingleFast
        ? `1 / 3 Agent 直出`
        : `1 / 3 Agent 探测中`;

  const statusChip = !run
    ? "结构预览"
    : run.status === "running"
      ? "执行中"
      : run.status === "completed"
        ? "已完成"
        : run.status === "stopped"
          ? "已中断"
          : "失败";

  return (
    <section className="cmav-shell" aria-label="C-MAV v2.1 自适应单多 Agent 算法协同视图">
      {/* Compact Header + Inline KPI Strip */}
      <div className="cmav-header">
        <div className="cmav-title-row">
          <IconGitBranch size={17} aria-hidden="true" />
          <h3>C-MAV v2.1 协同拓扑 · {title}</h3>
        </div>
        <div className="cmav-header-badges">
          <span className={`cmav-agent-count is-${isEscalated ? "multi" : "single"}`}>
            <IconRobot size={14} aria-hidden="true" />
            {agentPill}
          </span>
          {run && (
            <>
              <span className="cmav-kpi-chip">{run.total_tokens.toLocaleString()} tok</span>
              {run.elapsed_ms > 0 && (
                <span className="cmav-kpi-chip">{(run.elapsed_ms / 1000).toFixed(1)}s</span>
              )}
            </>
          )}
          <span className={`cmav-status-chip is-${run?.status ?? "preview"}`}>{statusChip}</span>
          {run?.status === "running" && onInterrupt && (
            <button type="button" className="cmav-stop-btn" onClick={onInterrupt}>
              <IconPlayerStop size={14} aria-hidden="true" />
              中断
            </button>
          )}
        </div>
      </div>

      {/* Main Two-Tier Architecture Diagram */}
      <div className="cmav-canvas">
        {/* Tier 1: Dual-Contract Input -> Agent 1 (Worker A) -> Zero-Param Invariant Gate */}
        <div className="cmav-stage1-row">
          <button
            type="button"
            className={`cmav-node is-${intakeState}${selectedNode === "intake" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("intake")}
          >
            <div className="cmav-node-top">
              <span className="cmav-role-tag is-system">双契约输入</span>
              <em className={`cmav-state-dot is-${intakeState}`}>{statusPillText(intakeState)}</em>
            </div>
            <strong>原稿指纹 &amp; C⁺ / C⁻</strong>
            <div className="cmav-chip-row">
              <span>{inProf?.file_count ?? 1} 文件</span>
              {(inProf?.slides ?? 0) > 0 && <span>{inProf?.slides} 页</span>}
              {(inProf?.formulas ?? 0) > 0 && <span>{inProf?.formulas} 公式</span>}
              {(inProf?.charts ?? 0) > 0 && <span>{inProf?.charts} 图表</span>}
              {(inProf?.tables ?? 0) > 0 && <span>{inProf?.tables} 表</span>}
              {inProf?.has_vba && <span>VBA</span>}
            </div>
          </button>

          <div className="cmav-arrow" aria-hidden="true">→</div>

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
            <strong>Worker A → 候选稿 Y_A</strong>
            <div className="cmav-mini-stats">
              <span>{wa ? `${wa.calls_used} 轮` : "原位编辑"}</span>
              <span>{wa ? `${wa.tokens.toLocaleString()} tok` : "待启动"}</span>
            </div>
          </button>

          <div className="cmav-arrow" aria-hidden="true">→</div>

          <button
            type="button"
            className={`cmav-node cmav-gate-node is-${gateState}${selectedNode === "invariant_gate" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("invariant_gate")}
          >
            <div className="cmav-node-top">
              <span className="cmav-role-tag is-gate">零参数门控</span>
              <em className={`cmav-state-dot is-${gateState}`}>
                {gate ? `v = ${gate.violation_count}` : statusPillText(gateState)}
              </em>
            </div>
            <strong>物理不变量校验 v(Y_A)</strong>
            <div className="cmav-invariant-pills">
              {gate ? (
                gate.checks.map((chk) => (
                  <span key={chk.code} className={chk.passed ? "is-ok" : "is-bad"}>
                    {chk.passed ? <IconCheck size={11} /> : <IconX size={11} />}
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

        {/* Fork Branch Indicator */}
        <div className="cmav-fork-bar" aria-hidden="true">
          <div className={`cmav-fork-branch is-upper${isSingleFast ? " is-hot" : isEscalated ? " is-dim" : ""}`}>
            ↓ 路径 A · v(Y_A) = 0 单路直出
          </div>
          <div className={`cmav-fork-branch is-lower${isEscalated ? " is-hot" : isSingleFast ? " is-dim" : ""}`}>
            ↓ 路径 B · v(Y_A) ≥ 1 扩编 3-Agent 异质核验
          </div>
        </div>

        {/* Tier 2: Dual Routing Lanes */}
        <div className="cmav-lanes">
          {/* Upper Lane: Single Fast Path */}
          <button
            type="button"
            className={`cmav-lane-fast is-${fastState}${selectedNode === "fast_deliver" ? " is-selected" : ""}`}
            onClick={() => setSelectedNode("fast_deliver")}
          >
            <div className="cmav-lane-head">
              <span className="cmav-role-tag is-fast">路径 A · 单路快路径 (1 Agent)</span>
              <strong>直接交付 Y_A → Y*</strong>
              <em className={`cmav-state-dot is-${fastState}`}>
                {isSingleFast ? "已放行（跳过 Agent 2 & 3）" : isEscalated ? "未放行（已升级）" : "v=0 直出"}
              </em>
            </div>
          </button>

          {/* Lower Lane: 3-Agent Parallel Heterogeneity Zone */}
          <div className={`cmav-lane-multi is-${isEscalated ? "active" : isSingleFast ? "skipped" : "standby"}`}>
            <div className="cmav-lane-head">
              <span className="cmav-role-tag is-multi">路径 B · 3-Agent 异质协同核验</span>
              <em className={`cmav-state-dot is-${isEscalated ? (run?.status === "completed" ? "done" : "running") : isSingleFast ? "bypassed" : "idle"}`}>
                {isEscalated
                  ? `活跃 ${activeAgents} Agent`
                  : isSingleFast
                    ? "已跳过（节省 2 Agent）"
                    : "v ≥ 1 自动展开"}
              </em>
            </div>

            <div className="cmav-multi-flow">
              <div className="cmav-parallel-col">
                <button
                  type="button"
                  className={`cmav-subnode is-${isEscalated ? "done" : isSingleFast ? "bypassed" : "idle"}${selectedNode === "worker_a" ? " is-selected" : ""}`}
                  onClick={() => setSelectedNode("worker_a")}
                >
                  <div className="cmav-node-top">
                    <span className="cmav-role-tag is-agent1">Agent 1</span>
                    <small>保真候选</small>
                  </div>
                  <strong>Y_A</strong>
                </button>

                <button
                  type="button"
                  className={`cmav-subnode is-${wbState}${selectedNode === "worker_b" ? " is-selected" : ""}`}
                  onClick={() => setSelectedNode("worker_b")}
                >
                  <div className="cmav-node-top">
                    <span className="cmav-role-tag is-agent2">Agent 2 · 完备优先</span>
                    <em className={`cmav-state-dot is-${wbState}`}>
                      {wbState === "running" && <IconLoader2 className="cmav-spin" size={11} />}
                      {statusPillText(wbState)}
                    </em>
                  </div>
                  <strong>Worker B → Y_B</strong>
                  <small>{wb ? `${wb.calls_used} 轮 · ${wb.tokens.toLocaleString()} tok` : "独立补全 C⁺"}</small>
                </button>
              </div>

              <div className="cmav-mini-arrow" aria-hidden="true">⇉</div>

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
                <strong>Deep OOXML Diff</strong>
                <small>{semanticHighlights.length > 0 ? `定位 ${semanticHighlights.length} 处结构差` : "[原稿, Y_A, Y_B] 差异定位"}</small>
              </button>

              <div className="cmav-mini-arrow" aria-hidden="true">→</div>

              <button
                type="button"
                className={`cmav-subnode is-${judgeState}${selectedNode === "visual_judge" ? " is-selected" : ""}`}
                onClick={() => setSelectedNode("visual_judge")}
              >
                <div className="cmav-node-top">
                  <span className="cmav-role-tag is-agent3">Agent 3 · 仲裁</span>
                  <em className={`cmav-state-dot is-${judgeState}`}>
                    {judgeState === "running" && <IconLoader2 className="cmav-spin" size={11} />}
                    {judge ? `采纳 ${judge.winner ?? "A"}` : statusPillText(judgeState)}
                  </em>
                </div>
                <strong>视觉对称裁决 → Y*</strong>
                <small>{judge ? `胜出：Candidate ${judge.winner ?? "A"}` : "靶向渲染 · 单调交付"}</small>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Compact Node Inspector */}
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
            <div className="cmav-compact-kv">
              <div className="cmav-kv-head"><IconFileAnalytics size={15} /> 双契约结构指纹</div>
              <div className="cmav-kv-pills">
                <span>文件 <b>{inProf?.file_count ?? 0}</b></span>
                <span>PPT <b>{inProf?.slides ?? 0} 页</b></span>
                <span>公式 <b>{inProf?.formulas ?? 0}</b></span>
                <span>图表 <b>{inProf?.charts ?? 0}</b></span>
                <span>表格 <b>{inProf?.tables ?? 0}</b></span>
                <span>VBA <b>{inProf?.has_vba ? "有" : "无"}</b></span>
              </div>
            </div>
          )}

          {selectedNode === "worker_a" && (
            <WorkerInspector
              agentTitle="Agent 1 · Worker A（保真优先）"
              worker={wa}
              emptyText="启动后实时展示 Worker A 轮次与产出。"
            />
          )}

          {selectedNode === "invariant_gate" && (
            <div className="cmav-gate-inspector">
              <div className="cmav-kv-head">
                <IconShieldCheck size={15} /> 零参数物理不变量体检
                {ooxmlDiff && (
                  <small className="cmav-diff-inline">
                    公式 {ooxmlDiff.input.formulas}→{ooxmlDiff.worker_a_out.formulas} · 页数 {ooxmlDiff.input.slides}→{ooxmlDiff.worker_a_out.slides} · 表格 {ooxmlDiff.input.tables}→{ooxmlDiff.worker_a_out.tables}
                  </small>
                )}
              </div>
              {gate ? (
                <ul className="cmav-gate-list">
                  {gate.checks.map((chk) => (
                    <li key={chk.code} className={chk.passed ? "is-pass" : "is-fail"}>
                      {chk.passed ? <IconCheck size={14} /> : <IconX size={14} />}
                      <span><b>{chk.label}</b>：{chk.detail}</span>
                    </li>
                  ))}
                  {run?.decision_reason && (
                    <li className="cmav-verdict-line"><strong>裁决：{run.decision_reason}</strong></li>
                  )}
                </ul>
              ) : (
                <p className="cmav-muted">等待 Worker A 产出后执行 F01/F02/F03 校验。</p>
              )}
            </div>
          )}

          {selectedNode === "fast_deliver" && (
            <div className="cmav-compact-kv">
              <div className="cmav-kv-head"><IconSparkles size={15} /> 单路快路径交付</div>
              <div className="cmav-kv-pills">
                <span>状态 <b>{isSingleFast ? "已直出交付 Y_A" : isEscalated ? "已升级 3-Agent" : "待门控判定"}</b></span>
                <span>交付件 <b>{run?.output_files.map((f) => f.name).join("、") || "待生成"}</b></span>
              </div>
            </div>
          )}

          {selectedNode === "worker_b" && (
            <WorkerInspector
              agentTitle="Agent 2 · Worker B（完备优先）"
              worker={wb}
              emptyText={isSingleFast ? "单路快路径已放行（v=0），未启动 Worker B。" : "触发升级后展示 Worker B 轨迹。"}
            />
          )}

          {selectedNode === "semantic_diff" && (
            <div className="cmav-gate-inspector">
              <div className="cmav-kv-head"><IconLayersIntersect size={15} /> Deep OOXML 语义差异</div>
              {semanticHighlights.length > 0 ? (
                <ul className="cmav-diff-list">
                  {semanticHighlights.map((line, i) => (
                    <li key={i}>{line}</li>
                  ))}
                </ul>
              ) : (
                <p className="cmav-muted">{isSingleFast ? "单路放行未进入双候选差异比对。" : "升级后定位差异页与公式改动。"}</p>
              )}
            </div>
          )}

          {selectedNode === "visual_judge" && (
            <div className="cmav-compact-kv">
              <div className="cmav-kv-head"><IconEye size={15} /> Agent 3 · 视觉对称仲裁</div>
              <div className="cmav-kv-pills">
                <span>胜出 <b>{judge ? `Candidate ${judge.winner ?? "A"}` : isSingleFast ? "无需仲裁" : "待裁决"}</b></span>
                {run && <span>总消耗 <b>{run.total_tokens.toLocaleString()} tok · {(run.elapsed_ms / 1000).toFixed(1)}s</b></span>}
              </div>
              {judge?.reason && <p className="cmav-judge-reason">{judge.reason}</p>}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

function WorkerInspector({
  agentTitle,
  worker,
  emptyText,
}: {
  agentTitle: string;
  worker?: CmavWorkerState | null;
  emptyText: string;
}) {
  const steps = worker?.steps ?? [];
  return (
    <div className="cmav-worker-inspector">
      <div className="cmav-kv-head">
        <IconCpu size={15} /> {agentTitle}
        {worker && (
          <small className="cmav-diff-inline">
            {worker.calls_used} 轮 · {worker.tokens.toLocaleString()} tok · {worker.done_flag ? "已收敛" : "进行中"} · 产出：{worker.out_files.join("、") || "—"}
          </small>
        )}
      </div>
      {steps.length > 0 ? (
        <div className="cmav-steps-wrap">
          <table className="cmav-steps-table">
            <thead>
              <tr>
                <th>轮次</th>
                <th>沙箱产出</th>
                <th>告警</th>
                <th>Token</th>
                <th>状态</th>
              </tr>
            </thead>
            <tbody>
              {steps.map((s) => (
                <tr key={s.turn}>
                  <td>#{s.turn}</td>
                  <td>{s.out_files?.length ? s.out_files.join(", ") : "探索中"}</td>
                  <td>{s.alarms?.length ? `${s.alarms.length} 项` : "无"}</td>
                  <td>{(s.tokens_total ?? 0).toLocaleString()}</td>
                  <td>{s.error ? "异常" : s.done_flag ? "收敛" : "推进"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="cmav-muted">{emptyText}</p>
      )}
    </div>
  );
}
