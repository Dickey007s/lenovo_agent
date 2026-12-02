"use client";

import { useCallback, useEffect, useState } from "react";
import {
  IconCheck,
  IconDownload,
  IconFileSpreadsheet,
  IconFileText,
  IconLoader2,
  IconPlayerPlay,
  IconPlayerStop,
  IconPresentation,
  IconRefresh,
  IconShieldCheck,
  IconX,
} from "@tabler/icons-react";
import {
  CmavVisualizer,
  type CmavTaskPreview,
  type CmavWorkerState,
} from "./cmav-visualizer";
import "./officeval-showcase.css";

type LiveTaskProfile = {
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

type LiveTaskItem = {
  task_id: string;
  title: string;
  file_type: string;
  domain: string;
  labor_hours: number;
  expected_path_hint: string;
  instruction: string;
  input_profile: LiveTaskProfile;
  input_files: { name: string; size: number; url: string }[];
};

type InvariantCheck = {
  code: string;
  label: string;
  passed: boolean;
  detail: string;
};

type LiveRunSnapshot = {
  run_id: string;
  task_id: string;
  title: string;
  file_type: string;
  labor_hours: number;
  instruction: string;
  model: string;
  status: "running" | "completed" | "failed" | "stopped";
  stage: string;
  current_activity?: string;
  force_multi_agent: boolean;
  max_worker_calls: number;
  error: string | null;
  decision: "single_fast_path" | "escalate_multi_agent" | null;
  decision_reason: string;
  routing_tradeoff?: {
    phase: string;
    active_agent_count: number;
    headline: string;
    rationale: string;
  };
  decision_variables: {
    input_profile?: LiveTaskProfile;
    ooxml_diff?: {
      input: LiveTaskProfile;
      worker_a_out: LiveTaskProfile;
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
      checks: InvariantCheck[];
    } | null;
    semantic_diff_highlights?: string[];
    judge?: {
      winner?: string;
      reason?: string;
    } | null;
  };
  total_tokens: number;
  elapsed_ms: number;
  input_files: { name: string; size: number; url: string }[];
  output_files: { name: string; url: string }[];
  visuals: { slot: string; label: string; url: string }[];
  logs: { ts: string; stage: string; message: string }[];
  workflow: unknown;
};

function FileIcon({ type }: { type: string }) {
  if (type.includes("Excel")) return <IconFileSpreadsheet aria-hidden="true" size={18} />;
  if (type.includes("PPT")) return <IconPresentation aria-hidden="true" size={18} />;
  return <IconFileText aria-hidden="true" size={18} />;
}

function profileChips(p?: LiveTaskProfile | null): string[] {
  if (!p) return [];
  const chips: string[] = [`${p.file_count} 份文件`];
  if (p.slides > 0) chips.push(`PPT ${p.slides} 页`);
  if (p.transitions > 0) chips.push(`切换动画 ${p.transitions} 页`);
  if (p.formulas > 0) chips.push(`公式 ${p.formulas} 条`);
  if (p.charts > 0) chips.push(`图表 ${p.charts} 个`);
  if (p.paragraphs > 0) chips.push(`段落 ${p.paragraphs}`);
  if (p.tables > 0) chips.push(`表格 ${p.tables} 个`);
  if (p.media_count > 0) chips.push(`媒体 ${p.media_count} 个`);
  if (p.has_vba) chips.push("含 VBA 宏");
  return chips;
}

export function OfficeValShowcase({ apiBase }: { apiBase: string }) {
  const [tasks, setTasks] = useState<LiveTaskItem[]>([]);
  const [runs, setRuns] = useState<LiveRunSnapshot[]>([]);
  const [selectedTaskId, setSelectedTaskId] = useState<string>("");
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [forceMulti, setForceMulti] = useState(false);
  const [busyStart, setBusyStart] = useState(false);
  const [error, setError] = useState("");
  const [zoomImg, setZoomImg] = useState<{ label: string; url: string } | null>(null);

  const loadTasksAndRuns = useCallback(async () => {
    try {
      const [tRes, rRes] = await Promise.all([
        fetch(`${apiBase}/v1/harness/officeval-live/tasks`),
        fetch(`${apiBase}/v1/harness/officeval-live/runs`),
      ]);
      if (!tRes.ok) throw new Error(`加载任务列表失败（HTTP ${tRes.status}）`);
      const tJson = (await tRes.json()) as { tasks: LiveTaskItem[] };
      setTasks(tJson.tasks);
      if (tJson.tasks.length > 0) {
        setSelectedTaskId((prev) => prev || tJson.tasks[0].task_id);
      }
      if (rRes.ok) {
        const rJson = (await rRes.json()) as { runs: LiveRunSnapshot[] };
        setRuns(rJson.runs);
        if (rJson.runs.length > 0) {
          setActiveRunId((prev) => prev ?? rJson.runs[0].run_id);
          setSelectedTaskId((prev) => prev || rJson.runs[0].task_id);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "加载实时环境失败");
    }
  }, [apiBase]);

  useEffect(() => {
    void loadTasksAndRuns();
  }, [loadTasksAndRuns]);

  const activeRun = runs.find((r) => r.run_id === activeRunId) ?? null;
  const activeRunStatus = activeRun?.status ?? null;

  useEffect(() => {
    if (!activeRunId || activeRunStatus !== "running") return;
    const timer = setInterval(() => {
      void fetch(`${apiBase}/v1/harness/officeval-live/runs/${activeRunId}`)
        .then((res) => (res.ok ? (res.json() as Promise<{ run: LiveRunSnapshot }>) : null))
        .then((payload) => {
          if (!payload) return;
          setRuns((prev) => {
            const exists = prev.some((item) => item.run_id === payload.run.run_id);
            return exists
              ? prev.map((item) => (item.run_id === payload.run.run_id ? payload.run : item))
              : [payload.run, ...prev];
          });
        })
        .catch(() => {});
    }, 1500);
    return () => clearInterval(timer);
  }, [apiBase, activeRunId, activeRunStatus]);

  async function handleStart() {
    const task = tasks.find((t) => t.task_id === selectedTaskId) ?? tasks[0];
    if (!task || busyStart) return;
    setBusyStart(true);
    setError("");
    try {
      const res = await fetch(`${apiBase}/v1/harness/officeval-live/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          task_id: task.task_id,
          force_multi_agent: forceMulti,
        }),
      });
      if (!res.ok) throw new Error(`启动失败（HTTP ${res.status}）`);
      const payload = (await res.json()) as { run: LiveRunSnapshot };
      setRuns((prev) => [payload.run, ...prev]);
      setActiveRunId(payload.run.run_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "启动失败");
    } finally {
      setBusyStart(false);
    }
  }

  async function handleStop() {
    if (!activeRunId) return;
    try {
      const res = await fetch(`${apiBase}/v1/harness/officeval-live/runs/${activeRunId}/stop`, {
        method: "POST",
      });
      if (!res.ok) return;
      const payload = (await res.json()) as { run: LiveRunSnapshot };
      setRuns((prev) => prev.map((item) => (item.run_id === payload.run.run_id ? payload.run : item)));
    } catch {}
  }

  const currentTask = tasks.find((t) => t.task_id === selectedTaskId) ?? tasks[0] ?? null;
  const vars = activeRun?.decision_variables;
  const gate = vars?.invariant_gate;
  const wa = vars?.worker_a;
  const wb = vars?.worker_b;
  const ooxmlDiff = vars?.ooxml_diff;
  const inProf = vars?.input_profile ?? currentTask?.input_profile;
  const isEscalated = activeRun?.decision === "escalate_multi_agent";

  return (
    <section className="ov-showcase" aria-label="OmegaUse-OfficeVal 真实办公文档实时执行">
      {error && <div className="ov-error" role="alert">{error}</div>}

      {/* Top Task Picker */}
      <div className="ov-task-picker">
        <div className="ov-picker-head">
          <div>
            <strong>选择 OmegaUse-OfficeVal 真实题目</strong>
            <span>锁定模型：DeepSeek-V4.1-Flash · Docker 隔离沙箱（noble-v2）</span>
          </div>
          <button type="button" className="ov-refresh-btn" onClick={() => void loadTasksAndRuns()}>
            <IconRefresh size={15} aria-hidden="true" /> 刷新
          </button>
        </div>
        <div className="ov-task-grid" role="tablist" aria-label="可选真实任务">
          {tasks.map((t) => (
            <button
              key={t.task_id}
              type="button"
              role="tab"
              aria-selected={t.task_id === currentTask?.task_id}
              className={`ov-task-pill${t.task_id === currentTask?.task_id ? " is-selected" : ""}`}
              onClick={() => {
                setSelectedTaskId(t.task_id);
                const matched = runs.find((r) => r.task_id === t.task_id);
                setActiveRunId(matched ? matched.run_id : null);
              }}
            >
              <div className="ov-task-pill-top">
                <span><FileIcon type={t.file_type} /> {t.file_type}</span>
                <em>{t.labor_hours}h</em>
              </div>
              <b>{t.title}</b>
              <small>{t.expected_path_hint}</small>
            </button>
          ))}
        </div>
      </div>

      {/* Selected Task I/O & Launch Bar */}
      {currentTask && (
        <article className="ov-launch-card">
          <div className="ov-launch-main">
            <div className="ov-launch-meta">
              <span className="ov-tag">{currentTask.task_id}</span>
              <span className="ov-tag">{currentTask.domain}</span>
              <span className="ov-tag">人工耗时基线 {currentTask.labor_hours}h</span>
            </div>
            <h2>{currentTask.title}</h2>
            <p className="ov-instruction">{currentTask.instruction}</p>
            <div className="ov-io-row">
              <div className="ov-io-group">
                <b>输入文档（点击可查看原文件）：</b>
                {currentTask.input_files.map((f) => (
                  <a key={f.name} href={`${apiBase}${f.url}`} download className="ov-dl-btn">
                    <IconDownload size={15} aria-hidden="true" /> {f.name}
                  </a>
                ))}
              </div>
              <div className="ov-io-group">
                <b>输入结构变量：</b>
                {profileChips(currentTask.input_profile).map((c) => (
                  <span key={c} className="ov-chip">{c}</span>
                ))}
              </div>
            </div>
          </div>
          <div className="ov-launch-actions">
            <label className="ov-force-check" title="默认由零参数不变量门控自主决策；勾选可强制验证 Stage 3 多 Agent 路径">
              <input
                type="checkbox"
                checked={forceMulti}
                onChange={(e) => setForceMulti(e.target.checked)}
              />
              <span>同时强制拉起 Stage 3 对照（验证多 Agent 路径）</span>
            </label>
            <button
              type="button"
              className="ov-start-btn"
              disabled={busyStart}
              onClick={() => void handleStart()}
            >
              {busyStart ? <IconLoader2 className="ov-spin" size={18} aria-hidden="true" /> : <IconPlayerPlay size={18} aria-hidden="true" />}
              {busyStart ? "正在启动沙箱…" : "开始真实执行"}
            </button>
          </div>
        </article>
      )}

      {/* Recent Runs Switcher (when >=1 live run exists) */}
      {runs.length > 0 && (
        <div className="ov-runs-bar" aria-label="本次实时执行记录">
          <span>实时执行记录：</span>
          {runs.slice(0, 6).map((r) => (
            <button
              key={r.run_id}
              type="button"
              className={`ov-run-tab${r.run_id === activeRun?.run_id ? " is-active" : ""}`}
              onClick={() => setActiveRunId(r.run_id)}
            >
              <b>{r.title}</b>
              <em className={`is-${r.status}`}>
                {r.status === "running"
                  ? "执行中…"
                  : r.decision === "escalate_multi_agent"
                    ? "多 Agent"
                    : r.status === "completed"
                      ? "单 Agent 放行"
                      : r.status}
              </em>
            </button>
          ))}
        </div>
      )}

      {/* Live Interactive C-MAV v2.1 Topology Preview & Real-Time Cockpit */}
      {!activeRun && currentTask && (
        <CmavVisualizer task={currentTask} run={null} />
      )}

      {/* Live Execution Cockpit (Trade-off Banner + C-MAV Visualizer + Key Decision Variables + Real Output) */}
      {activeRun && (
        <div className="ov-live-cockpit">
          {/* 0. Live Computation Status & Single-vs-Multi Trade-off Board */}
          <section className={`ov-tradeoff-card is-${activeRun.routing_tradeoff?.phase ?? "evaluating_single"}`} aria-label="实时计算状态与单多Agent权衡">
            <div className="ov-tradeoff-head">
              <div className="ov-tradeoff-status">
                {activeRun.status === "running" && <IconLoader2 className="ov-spin" size={18} aria-hidden="true" />}
                <div>
                  <strong>{activeRun.routing_tradeoff?.headline ?? activeRun.current_activity ?? "准备实时沙箱执行"}</strong>
                  <p className="ov-activity-line">{activeRun.current_activity || activeRun.decision_reason}</p>
                </div>
              </div>
              <span className={`ov-agent-badge is-${isEscalated ? "multi" : "single"}`}>
                活跃 Agent：{activeRun.routing_tradeoff?.active_agent_count ?? (isEscalated ? 3 : 1)} 个
              </span>
            </div>
            <p className="ov-tradeoff-rationale">
              {activeRun.routing_tradeoff?.rationale ?? activeRun.decision_reason}
            </p>
            <div className="ov-live-metrics">
              <div>
                <span>执行模式</span>
                <b>{activeRun.decision === null ? "单 Agent 先行探测（待体检决策）" : isEscalated ? "多 Agent 并行协同核验" : "单 Agent 快路径收敛"}</b>
              </div>
              <div>
                <span>模型交互轮次</span>
                <b>
                  Worker A {wa?.calls_used ?? 0} 轮
                  {wb ? ` · Worker B ${wb.calls_used} 轮` : ""}
                </b>
              </div>
              <div>
                <span>实时 Token</span>
                <b>{activeRun.total_tokens.toLocaleString()} tokens</b>
              </div>
              <div>
                <span>实时耗时</span>
                <b>{(activeRun.elapsed_ms / 1000).toFixed(1)}s</b>
              </div>
            </div>
          </section>

          {/* 1. Dedicated C-MAV v2.1 Multi-Agent Algorithm Visualizer */}
          <CmavVisualizer
            task={currentTask}
            run={activeRun}
            onInterrupt={activeRun.status === "running" ? () => void handleStop() : undefined}
          />

          {/* 2. Key Decision Variables: WHY Single vs Multi Agent */}
          <section className="ov-vars-grid" aria-label="单多 Agent 判定关键变量">
            {/* Col 1: Input Variables */}
            <div className="ov-var-card">
              <h3>1. 输入结构变量（决定初始负担）</h3>
              <dl className="ov-kv">
                <div><dt>输入文件</dt><dd>{inProf?.file_count ?? 0} 份（{(inProf?.file_types ?? []).join(" / ") || activeRun.file_type}）</dd></div>
                <div><dt>公式 / 图表</dt><dd>{inProf?.formulas ?? 0} 条公式 · {inProf?.charts ?? 0} 个图表</dd></div>
                <div><dt>页面 / 段落</dt><dd>{inProf?.slides ?? 0} 页 PPT · {inProf?.paragraphs ?? 0} 段 / {inProf?.tables ?? 0} 表</dd></div>
                <div><dt>VBA / 媒体</dt><dd>{inProf?.has_vba ? "含 VBA 宏" : "无 VBA"} · {inProf?.media_count ?? 0} 个媒体</dd></div>
              </dl>
            </div>

            {/* Col 2: Worker A Execution & OOXML Diff */}
            <div className="ov-var-card">
              <h3>2. Worker A 实测与 OOXML 前后变化</h3>
              {wa ? (
                <dl className="ov-kv">
                  <div><dt>探索轮次</dt><dd>已执行 {wa.calls_used} 轮 · {wa.done_flag ? "主动声明收敛" : "执行中 / 待收敛"}</dd></div>
                  <div><dt>Worker A 算力与产出</dt><dd>{wa.tokens.toLocaleString()} tokens · 产出 {wa.out_files.length} 个文件</dd></div>
                  <div>
                    <dt>结构前后对照</dt>
                    <dd>
                      {ooxmlDiff
                        ? `公式 ${ooxmlDiff.input.formulas}→${ooxmlDiff.worker_a_out.formulas} · 页数 ${ooxmlDiff.input.slides}→${ooxmlDiff.worker_a_out.slides} · 表格 ${ooxmlDiff.input.tables}→${ooxmlDiff.worker_a_out.tables}`
                        : "待本阶段结束统计…"}
                    </dd>
                  </div>
                  <div><dt>物理告警</dt><dd>{wa.alarms.length ? wa.alarms.join("；") : "无结构破坏告警"}</dd></div>
                </dl>
              ) : (
                <p className="ov-waiting-note"><IconLoader2 className="ov-spin" size={16} /> 正在隔离沙箱内执行 Worker A（保真优先），完成后自动进入零参数门控体检…</p>
              )}
            </div>

            {/* Col 3: Zero-Param Invariant Gate Verdict */}
            <div className={`ov-var-card ov-gate-card${activeRun.decision ? (isEscalated ? " is-escalate" : " is-fast") : ""}`}>
              <h3><IconShieldCheck size={17} aria-hidden="true" /> 3. 零参数不变量门控（判定依据）</h3>
              {gate ? (
                <>
                  <ul className="ov-invariants">
                    {gate.checks.map((chk) => (
                      <li key={chk.code} className={chk.passed ? "is-pass" : "is-fail"}>
                        {chk.passed ? <IconCheck size={16} aria-hidden="true" /> : <IconX size={16} aria-hidden="true" />}
                        <span><b>{chk.label}</b>：{chk.detail}</span>
                      </li>
                    ))}
                  </ul>
                  <div className={`ov-decision-banner ${isEscalated ? "is-escalate" : "is-fast"}`}>
                    <strong>{isEscalated ? `决策：升级多 Agent（违背数 v=${gate.violation_count}）` : "决策：单 Agent 快路径放行（违背数 v=0）"}</strong>
                    <p>{activeRun.decision_reason}</p>
                  </div>
                </>
              ) : (
                <p className="ov-waiting-note">等待 Worker A 产出的候选文件进行 F01 / F02 / F03 零参数不变量体检…</p>
              )}
            </div>
          </section>

          {/* 3. Escalation Details (only if escalated or Worker B running) */}
          {(wb || vars?.judge || (vars?.semantic_diff_highlights?.length ?? 0) > 0) && (
            <section className="ov-multi-panel" aria-label="多 Agent 升级与仲裁结果">
              <h3>Stage 3 · 异质多 Agent 并行补救与 Deep OOXML 对称仲裁</h3>
              <div className="ov-multi-grid">
                <div>
                  <b>Worker B（完整优先 · Agent 2）</b>
                  <p>{wb ? `已执行 ${wb.calls_used} 轮 · ${wb.tokens.toLocaleString()} tokens · 产出 ${wb.out_files.join(", ") || "准备中"}` : "正在独立沙箱运行 Worker B…"}</p>
                </div>
                <div>
                  <b>零 LLM Deep OOXML Semantic Diff</b>
                  <p>{vars?.semantic_diff_highlights?.join(" ｜ ") || "待 Worker B 候选稿就绪后生成跨候选语义差异…"}</p>
                </div>
                <div>
                  <b>Diff-Guided 视觉仲裁（Agent 3）</b>
                  <p>{vars?.judge ? `胜出：Candidate ${vars.judge.winner ?? "A"} — ${vars.judge.reason ?? ""}` : "等待渲染差异页并提交对称裁决…"}</p>
                </div>
              </div>
            </section>
          )}

          {/* 4. Real Output Downloads & Rendered Before/After Visuals */}
          <section className="ov-delivery-panel" aria-label="实时交付文档与前后效果">
            <div className="ov-delivery-head">
              <div>
                <h3>真实输出与前后对比</h3>
                <span>
                  模型：{activeRun.model} · 总算力：{activeRun.total_tokens.toLocaleString()} tokens
                  {activeRun.elapsed_ms > 0 ? ` · 耗时 ${(activeRun.elapsed_ms / 1000).toFixed(1)}s` : ""}
                </span>
              </div>
              <div className="ov-downloads">
                {activeRun.input_files.map((f) => (
                  <a key={`in-${f.name}`} href={`${apiBase}${f.url}`} download className="ov-dl-btn">
                    <IconDownload size={15} aria-hidden="true" /> 输入：{f.name}
                  </a>
                ))}
                {activeRun.output_files.map((f) => (
                  <a key={`out-${f.name}`} href={`${apiBase}${f.url}`} download className="ov-dl-btn is-primary">
                    <IconDownload size={15} aria-hidden="true" /> 输出交付：{f.name}
                  </a>
                ))}
                {activeRun.status === "running" && (
                  <button type="button" className="ov-stop-btn" onClick={() => void handleStop()}>
                    <IconPlayerStop size={15} aria-hidden="true" /> 中断执行
                  </button>
                )}
              </div>
            </div>

            {activeRun.error && <div className="ov-error" role="alert">{activeRun.error}</div>}

            {activeRun.visuals.length > 0 && (
              <div className="ov-visual-grid">
                {activeRun.visuals.map((v) => (
                  <figure key={v.slot} onClick={() => setZoomImg({ label: v.label, url: `${apiBase}${v.url}` })}>
                    <img src={`${apiBase}${v.url}`} alt={`${activeRun.title} - ${v.label}`} />
                    <figcaption>{v.label}</figcaption>
                  </figure>
                ))}
              </div>
            )}

            {activeRun.logs.length > 0 && (
              <div className="ov-logs-card">
                <div className="ov-logs-head">
                  <strong>实时算法执行日志流</strong>
                  <span>{activeRun.logs.length} 条记录（每 1.5s 自动同步）</span>
                </div>
                <ul>
                  {activeRun.logs.map((entry, idx) => (
                    <li key={idx}><b>[{entry.stage}]</b> {entry.message}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        </div>
      )}

      {zoomImg && (
        <div className="ov-lightbox" role="dialog" aria-modal="true" aria-label={zoomImg.label} onClick={() => setZoomImg(null)}>
          <div className="ov-lightbox-inner" onClick={(e) => e.stopPropagation()}>
            <header>
              <strong>{zoomImg.label}</strong>
              <button type="button" onClick={() => setZoomImg(null)} aria-label="关闭大图"><IconX size={18} /></button>
            </header>
            <img src={zoomImg.url} alt={zoomImg.label} />
          </div>
        </div>
      )}
    </section>
  );
}
