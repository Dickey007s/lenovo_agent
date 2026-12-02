"use client";

import { useEffect, useRef, useState } from "react";
import { IconFileText, IconLoader2, IconScissors } from "@tabler/icons-react";
import { DEMO_MINUTES } from "./minutes-demo";
import { simulatedBody } from "./demo-mode";
import type { MinutesSeed } from "./todo-batch";

type SplitResponse = Omit<MinutesSeed, "id" | "minutes"> & { is_multi: boolean };
const listedReasons = new Set(["human", "conditional", "inactive", "unclear", "duplicate"]);

function readSplit(value: unknown, minutes: string): SplitResponse | null {
  const raw = value as Partial<SplitResponse> | null;
  if (!raw || typeof raw !== "object" || !Array.isArray(raw.todos) || typeof raw.is_multi !== "boolean"
    || (raw.method !== "rules" && raw.method !== "model")) return null;
  if (raw.todos.some(item => !item || typeof item.instruction !== "string" || !item.instruction.trim())
    || raw.is_multi !== (raw.todos.length >= 2)) return null;
  if (raw.todos.some(item => item.candidate_kind !== undefined && item.candidate_kind !== "task" && item.candidate_kind !== "proposal")) return null;
  if (raw.todos.some(item => item.member_quotes !== undefined && (!Array.isArray(item.member_quotes) ||
    item.member_quotes.length === 1 || item.member_quotes.length > 8 || new Set(item.member_quotes).size !== item.member_quotes.length ||
    item.member_quotes.some(q => typeof q !== "string" || q.trim().length < 2 || q.length > 600 || !minutes.includes(q))))) return null;
  if (raw.human_followups !== undefined && (!Array.isArray(raw.human_followups) || raw.human_followups.length > 32 ||
      raw.human_followups.some(note => !Array.isArray(note?.quotes) || note.quotes.length < 1 || note.quotes.length > 3 ||
        note.quotes.some(q => typeof q !== "string" || !q.trim() || q.length > 600)))) return null;
  if (raw.deferred_checks !== undefined && (!Array.isArray(raw.deferred_checks) || raw.deferred_checks.length > 32 ||
    raw.deferred_checks.some(note => !note || [note.topic_quote, note.source_quote, note.trigger_quote].some(q =>
      typeof q !== "string" || !q.trim() || q.length > 600 || !minutes.includes(q)) || !note.source_quote.includes(note.trigger_quote)))) return null;
  if ((raw.listed_actions !== undefined && typeof raw.listed_actions !== "boolean") ||
    (raw.listed_transcript !== undefined && typeof raw.listed_transcript !== "boolean") ||
    (raw.listed_review !== undefined && (!Array.isArray(raw.listed_review) || raw.listed_review.length > 32 || raw.listed_review.some(row =>
      !row || !listedReasons.has(row.reason) || typeof row.source_quote !== "string" || !row.source_quote.trim() ||
      row.source_quote.length > 600 || !minutes.includes(row.source_quote)))) ||
    (raw.listed_actions ? raw.method !== "rules" : raw.listed_transcript || !!raw.listed_review?.length)) return null;
  const todos = raw.todos.map(item => ({ title: String(item.title ?? ""), instruction: item.instruction, source_quote: typeof item.source_quote === "string" ? item.source_quote.trim() : "", candidate_kind:item.candidate_kind, member_quotes:item.member_quotes }));
  return { is_multi: raw.is_multi, method: raw.method, summary: String(raw.summary ?? ""), todos,
    correction_quote: typeof raw.correction_quote === "string" ? raw.correction_quote : undefined,
    human_followups: raw.human_followups, deferred_checks: raw.deferred_checks,
    listed_actions: raw.listed_actions, listed_transcript: raw.listed_transcript, listed_review: raw.listed_review };
}

// The single-task editor may accept one draft; Demo2 reviews every nonempty list in place.
export function MinutesIntake({ apiBase, headers, disabled, onSingle, onList }: {
  apiBase: string; headers: Record<string, string>; disabled?: boolean;
  onSingle?: (instruction: string) => void; onList: (seed: Omit<MinutesSeed, "id">) => void;
}) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [emptyReview, setEmptyReview] = useState<Omit<MinutesSeed, "id"> | null>(null);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  async function split() {
    if (busy || request.current) return;
    if (Array.from(text.trim()).length > 60000) {
      setMessage("纪要超过 60000 字，请只粘贴会议待办段落。");
      return;
    }
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setMessage("");
    setEmptyReview(null);
    try {
      const response = await fetch(`${apiBase}/v1/harness/minutes/split`, {
        method: "POST", headers, body: JSON.stringify({ minutes: text, ...simulatedBody() }), signal: AbortSignal.any([controller.signal, AbortSignal.timeout(90000)]),
      });
      if (!response.ok) {
        const detail = await response.json().then(body => body?.detail).catch(() => null);
        throw new Error(typeof detail === "string" ? detail : `拆分失败（HTTP ${response.status}）`);
      }
      const result = readSplit(await response.json(), text.replace(/\r\n?/g, "\n"));
      if (controller.signal.aborted) return;
      if (!result) throw new Error("拆分结果无法读取，请重新拆分");
      if (!result.todos.length && !result.human_followups?.length && !result.deferred_checks?.length && !result.listed_review?.length) {
        setEmptyReview({ ...result, minutes: text });
        setMessage(result.correction_quote ? `按会末更正核对后没有候选，未启动任务。原文：${result.correction_quote}` :
          result.method === "rules" ? "规则未识别到当前待办列表。可修改纪要后再拆分；未启动任务。" : "模型未识别到当前待办。可核对纪要后再拆分；未启动任务。");
        return;
      }
      if (!result.listed_actions && !result.deferred_checks?.length && !result.human_followups?.length && !result.is_multi && onSingle && result.todos[0].candidate_kind !== "proposal") { onSingle(result.todos[0].instruction); setMessage(`已填入 1 项待办 · ${result.method === "rules" ? "规则拆分" : "模型拆分"} · 待确认`); }
      else onList({ ...result, minutes: text });
    } catch (error) {
      if (!controller.signal.aborted) setMessage(error instanceof Error ? error.message : "拆分失败，请稍后重试");
    } finally {
      request.current = null;
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <details className="minutes-intake">
    <summary><IconFileText aria-hidden="true"/>从会议纪要拆分待办</summary>
    <textarea aria-label="会议纪要" value={text} disabled={disabled || busy} placeholder="粘贴会议纪要全文" onChange={event => { setText(event.target.value); setEmptyReview(null); setMessage(""); }}/>
    <div>
      <button type="button" className="minutes-demo" disabled={disabled || busy} onClick={() => { setText(DEMO_MINUTES); setMessage(""); setEmptyReview(null); }}>载入示例纪要</button>
      <button type="button" className="minutes-split" disabled={disabled || busy || text.trim().length < 10} onClick={() => void split()}>
        {busy ? <IconLoader2 aria-hidden="true"/> : <IconScissors aria-hidden="true"/>}{busy ? "正在拆分" : "拆分待办"}
      </button>
    </div>
    {message && <p role="status" className="minutes-message">{message}</p>}
    {emptyReview && <button type="button" className="minutes-demo" disabled={disabled || busy} onClick={() => onList(emptyReview)}>到确认页补记人工跟进</button>}
  </details>;
}
