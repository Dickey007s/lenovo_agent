"use client";

import { useCallback, useEffect, useState } from "react";
import {
  IconDownload,
  IconFileSpreadsheet,
  IconFileText,
  IconLoader2,
  IconPlayerPlay,
  IconPlayerStop,
  IconPresentation,
  IconRefresh,
  IconX,
} from "@tabler/icons-react";
import {
  CmavVisualizer,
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
  if (type.includes("Excel")) return <IconFileSpreadsheet aria-hidden="true" size={16} />;
  if (type.includes("PPT")) return <IconPresentation aria-hidden="true" size={16} />;
  return <IconFileText aria-hidden="true" size={16} />;
}

function compactStructure(p?: LiveTaskProfile | null): string {
  if (!p) return "";
  const parts: string[] = [];
  if (p.slides > 0) parts.push(`${p.slides}页`);
  if (p.formulas > 0) parts.push(`${p.formulas}公式`);
  if (p.charts > 0) parts.push(`${p.charts}图表`);
  if (p.tables > 0) parts.push(`${p.tables}表`);
  if (p.transitions > 0) parts.push(`${p.transitions}动画`);
  if (p.has_vba) parts.push("VBA");
  if (!parts.length) parts.push(`${p.file_count}文件`);
  return parts.slice(0, 3).join(" · ");
}

function profileChips(p?: LiveTaskProfile | null): string[] {
  if (!p) return [];
  const chips: string[] = [`${p.file_count} 份文件`];
  if (p.slides > 0) chips.push(`PPT ${p.slides} 页`);
  if (p.transitions > 0) chips.push(`切换动画 ${p.transitions}`);
  if (p.formulas > 0) chips.push(`公式 ${p.formulas}`);
  if (p.charts > 0) chips.push(`图表 ${p.charts}`);
  if (p.tables > 0) chips.push(`表格 ${p.tables}`);
  if (p.media_count > 0) chips.push(`媒体 ${p.media_count}`);
  if (p.has_vba) chips.push("VBA 宏");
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

  return (
    <section className="ov-showcase" aria-label="OmegaUse-OfficeVal 真实办公文档实时执行">
      {error && <div className="ov-error" role="alert">{error}</div>}

      {/* 1. Compact Task Selector Strip */}
      <div className="ov-picker">
        <div className="ov-picker-head">
          <div className="ov-picker-title">
            <strong>真实文档样本</strong>
            <span>DeepSeek-V4.1-Flash · Docker 沙箱</span>
          </div>
          <button type="button" className="ov-icon-btn" onClick={() => void loadTasksAndRuns()}>
            <IconRefresh size={14} aria-hidden="true" /> 刷新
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
              <small>{compactStructure(t.input_profile)}</small>
            </button>
          ))}
        </div>

        {/* Slim Launch Bar inside the same card */}
        {currentTask && (
          <div className="ov-launch-bar">
            <div className="ov-launch-info">
              <div className="ov-launch-tags">
                <span className="ov-tag">{currentTask.task_id}</span>
                {profileChips(currentTask.input_profile).map((c) => (
                  <span key={c} className="ov-chip">{c}</span>
                ))}
              </div>
              <details className="ov-fold">
                <summary>查看任务指令与原稿文件（{currentTask.input_files.length} 份）</summary>
                <p className="ov-instruction">{currentTask.instruction}</p>
                <div className="ov-downloads">
                  {currentTask.input_files.map((f) => (
                    <a key={f.name} href={`${apiBase}${f.url}`} download className="ov-dl-btn">
                      <IconDownload size={14} aria-hidden="true" /> {f.name}
                    </a>
                  ))}
                </div>
              </details>
            </div>
            <div className="ov-launch-actions">
              <label className="ov-force-check" title="默认由零参数不变量门控自主决策；勾选可强制验证 Stage 3 多 Agent 路径">
                <input
                  type="checkbox"
                  checked={forceMulti}
                  onChange={(e) => setForceMulti(e.target.checked)}
                />
                <span>强制多 Agent 对照</span>
              </label>
              <button
                type="button"
                className="ov-start-btn"
                disabled={busyStart}
                onClick={() => void handleStart()}
              >
                {busyStart ? <IconLoader2 className="ov-spin" size={16} aria-hidden="true" /> : <IconPlayerPlay size={16} aria-hidden="true" />}
                {busyStart ? "启动中…" : "开始真实执行"}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* 2. Compact Run History Switcher */}
      {runs.length > 0 && (
        <div className="ov-runs-bar" aria-label="本次实时执行记录">
          <span className="ov-runs-label">实机记录</span>
          {runs.slice(0, 6).map((r) => (
            <button
              key={r.run_id}
              type="button"
              className={`ov-run-tab${r.run_id === activeRun?.run_id ? " is-active" : ""}`}
              onClick={() => setActiveRunId(r.run_id)}
            >
              <b>{r.title}</b>
              <em className={`is-${r.decision === "escalate_multi_agent" ? "multi" : r.status}`}>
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

      {/* 3. Visual Centerpiece 1: Diagram-First C-MAV v2.1 Topology */}
      {(activeRun || currentTask) && (
        <CmavVisualizer
          task={currentTask}
          run={activeRun}
          onInterrupt={activeRun?.status === "running" ? () => void handleStop() : undefined}
        />
      )}

      {/* 4. Visual Centerpiece 2: Before/After Rendered Visuals + Downloads */}
      {activeRun && (
        <section className="ov-delivery-panel" aria-label="实时交付文档与前后效果">
          <div className="ov-delivery-head">
            <div className="ov-delivery-title">
              <h3>前后渲染对比与交付件</h3>
              <span>{activeRun.model}</span>
            </div>
            <div className="ov-downloads">
              {activeRun.input_files.map((f) => (
                <a key={`in-${f.name}`} href={`${apiBase}${f.url}`} download className="ov-dl-btn">
                  <IconDownload size={14} aria-hidden="true" /> 原稿：{f.name}
                </a>
              ))}
              {activeRun.output_files.map((f) => (
                <a key={`out-${f.name}`} href={`${apiBase}${f.url}`} download className="ov-dl-btn is-primary">
                  <IconDownload size={14} aria-hidden="true" /> 交付：{f.name}
                </a>
              ))}
              {activeRun.status === "running" && (
                <button type="button" className="ov-stop-btn" onClick={() => void handleStop()}>
                  <IconPlayerStop size={14} aria-hidden="true" /> 中断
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
            <details className="ov-fold ov-logs-fold">
              <summary>查看原始执行日志（{activeRun.logs.length} 条）</summary>
              <ul className="ov-logs-list">
                {activeRun.logs.map((entry, idx) => (
                  <li key={idx}><b>[{entry.stage}]</b> {entry.message}</li>
                ))}
              </ul>
            </details>
          )}
        </section>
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
