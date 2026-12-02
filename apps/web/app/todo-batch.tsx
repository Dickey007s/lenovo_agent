"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { IconArrowBackUp, IconArrowsExchange, IconCheck, IconChevronDown, IconFileText, IconChevronRight, IconLoader2, IconPlayerPlay, IconPlus, IconRobot, IconWand } from "@tabler/icons-react";
import type { HarnessRun } from "./harness-workbench";
import { isPendingJudgment, type JudgmentJump, WorkflowTree } from "./workflow-tree";
import { OfficeValShowcase } from "./officeval-showcase";
import { todoSummary } from "./todo-summary";
import { simulatedBody } from "./demo-mode";

export const OFFICE_TODO_SETS = [
  { name: "日常办公", instructions: [
    "整理招聘要求。\n阅读《文本评测岗位JD.docx》，摘出一项明确的岗位要求，形成招聘核对要点。引用一段完整、连续且能唯一定位的原文。只整理岗位要求，不评判候选人。",
    "核对一笔往来账。\n阅读《2026往来明细.xlsx》，找出绵阳长城发展融资担保有限公司的期初余额、本期借方发生额和期末余额，形成一条账面核对记录。引用该公司完整连续的表格原文。不将余额视为已收款，不推断逾期。",
    "准备入职与招聘交接清单。\n帮行政同事整理全员通用办公软件，帮招聘同事整理外卖商户BD岗位要求。资料在入职物资权限软件分配和对应岗位说明中。保留原文依据，不开通权限、不作录用决定。",
  ] },
  { name: "人事资料整理", instructions: [
    "整理通用办公软件清单。\n阅读《入职物资权限软件分配.pdf》，只摘出全体员工通用的软件配置，形成一条清单，引用完整连续原文。不判断个人例外，不实际安装软件。",
    "整理商务岗位要求。\n阅读《外卖商户BD岗位JD.docx》，摘出一项明确的岗位要求，形成一条招聘核对要点。引用完整连续原文，不评判候选人。",
    "准备两个岗位的招聘要点。\n招聘同事要查阅文本评测岗位和外卖商户BD岗位的任职要求，请整理要点并保留原文依据。不比较候选人，也不要把不同岗位要求合成共同门槛。",
  ] },
  { name: "办公准备 · 自主分工", instructions: [
    "准备今日办公摘要。\n行政同事需要《3月20日-4月20日入职时间表.csv》中吴嘉木的入职日期、岗位和特殊备注；招聘同事需要《文本评测岗位JD.docx》的必备条件，本摘要不包含加分项；财务同事需要《2026往来明细.xlsx》中绵阳长城发展融资担保有限公司的其他应收往来这一行的期初方向、期初余额、本期借贷方发生额、期末方向和期末余额。分主题整理页面摘要，附各自原文。仅摘录已写明的信息，空白字段保留为空白，不推断付款、核销、逾期或风险，不执行人事或财务操作。",
    "整理商务岗位要求。\n从《外卖商户BD岗位JD.docx》摘录学历和沟通要求，保留优秀者可放宽等原文条件。形成便于招聘同事查阅的两项要点，附依据，不额外定义硬性门槛，不评价候选人。",
    "核对一笔往来账。\n从《2026往来明细.xlsx》摘录绵阳长城发展融资担保有限公司的其他应收往来这一行，列出期初方向、期初余额、本期借方、本期贷方、期末方向和期末余额，附原始行。只整理这一科目，空白字段保留为空白，不推断付款、核销、逾期或风险，不修改文件。",
  ] },
  { name: "蜂群 · 一波波并行", instructions: [
    "本周办公盘点。请分别核对以下要求：\n1. 阅读《3月20日-4月20日入职时间表.csv》，摘出吴嘉木的入职日期、岗位和特殊备注，附原文。\n2. 阅读《入职物资权限软件分配.pdf》，摘出全体员工通用的软件配置，附原文。\n3. 阅读《文本评测岗位JD.docx》，摘出全部必备条件，附原文。\n4. 阅读《外卖商户BD岗位JD.docx》，摘出学历和沟通要求，附原文。\n5. 阅读《2026往来明细.xlsx》，摘出绵阳长城发展融资担保有限公司其他应收往来的期初余额、本期借贷方发生额和期末余额，附原始行。\n6. 在以上五项都完成后，汇总成一份本周办公要点，逐项注明出处。\n只在页面整理，不修改原文件。",
  ] },
];
const DEFAULT_TODO_SET = 2;
export const BATCH_EXAMPLES = OFFICE_TODO_SETS[DEFAULT_TODO_SET].instructions;

type MinutesPosition = { first: number; last: number };
type Entry = { instruction: string; title?: string; key: string; runId?: string; error?: string; source?: string; repeatedSource?: string; included?: boolean; manualSource?: MinutesPosition; proposal?: boolean; members?: string[]; originalInstruction?: string };

// To-dos split from meeting minutes. They only pre-fill the list; nothing starts until the user confirms.
export type MinutesSeed = {
  id: number; method: "model" | "rules"; summary: string; minutes: string;
  correction_quote?: string;
  human_followups?: { quotes: string[] }[];
  deferred_checks?: { topic_quote: string; source_quote: string; trigger_quote: string }[];
  listed_actions?: boolean;
  listed_transcript?: boolean;
  listed_review?: { source_quote: string; reason: "human" | "conditional" | "inactive" | "unclear" | "duplicate" }[];
  todos: { title: string; instruction: string; source_quote: string; candidate_kind?: "task" | "proposal"; member_quotes?: string[] }[];
};
function locateMinutesQuote(minutes: string, quote: string) {
  const normalized = minutes.replace(/\s/g, ""), needle = quote.replace(/\s/g, "");
  const start = needle ? normalized.indexOf(needle) : -1;
  if (start < 0) return {source: ""};
  if (normalized.lastIndexOf(needle) !== start) return {source: "", repeatedSource: quote};
  // The splitter tolerates whitespace; display the actual original rather than the model's spelling.
  const offsets = Array.from(minutes.matchAll(/\S/g), match => match.index!);
  const source = minutes.slice(offsets[start], offsets[start + needle.length - 1] + 1);
  return {source: source.length <= 600 ? source : ""};
}

const entriesFromSeed = (seed?: MinutesSeed | null): Entry[] =>
  seed ? seed.todos.map(todo => {
    const located = locateMinutesQuote(seed.minutes, todo.source_quote);
    return { title: seed.method === "rules" ? todo.title.split("：请")[0] : todo.title, instruction: todo.instruction, key: "", ...located, members: todo.member_quotes, originalInstruction: (seed.listed_actions || todo.member_quotes?.length) ? todo.instruction : undefined, proposal: todo.candidate_kind === "proposal", included: !seed.listed_actions && Boolean(located.source) && todo.candidate_kind !== "proposal" };
  }) : EMPTY_ENTRIES();

const minuteLines = (minutes: string) => minutes.split(/\r\n?|\n/);
const lineLabel = ({ first, last }: MinutesPosition) => first === last ? `第 ${first} 行` : `第 ${first} 至 ${last} 行`;
const reviewLabels = { human: "留给人工核对", conditional: "有条件或仅为建议", inactive: "已完成或撤回", unclear: "执行要求待核实", duplicate: "与清单其他条目重复" };

function quotePosition(minutes: string, q: string): MinutesPosition | undefined {
  const source = locateMinutesQuote(minutes, q).source;
  if (!source) return;
  const first = minuteLines(minutes.slice(0, minutes.indexOf(source))).length;
  return {first, last:first + minuteLines(source).length - 1};
}

const containsLine = (pos: MinutesPosition | undefined, line: number) => !!pos && line >= pos.first && line <= pos.last;

function ManualFollowupPicker({minutes, reason, onAdd}: {
  minutes: string; reason: (line: number) => string; onAdd: (line: number) => void;
}) {
  const [line, setLine] = useState(0);
  const lines = minuteLines(minutes);
  const blocked = reason(line);
  return <details className="todo-source manual-followup-picker"><summary>从原文补记人工跟进</summary>
    <label>纪要原文行<select value={line} onChange={event => setLine(Number(event.target.value))}>
      <option value={0}>选择原文行</option>
      {lines.map((s,i) => s.trim() && <option value={i+1} key={i}>第 {i+1} 行：{s.trim().slice(0,48)}</option>)}
    </select></label>
    {!!line && <><blockquote>{lines[line-1]}</blockquote><MinutesContext minutes={minutes} position={{first:line,last:line}}/></>}
    {blocked && <p role="status">{blocked}</p>}
    <button type="button" disabled={!line || !!blocked} onClick={() => {onAdd(line); setLine(0);}}><IconPlus aria-hidden="true" size={16}/>记为人工跟进</button>
  </details>;
}

function MinutesContext({ minutes, position }: { minutes: string; position: MinutesPosition }) {
  const lines = minuteLines(minutes);
  const previous = lines.slice(0, position.first - 1).map(s => s.trim()).filter(Boolean).pop();
  const next = lines.slice(position.last).find(s => s.trim());
  return previous || next ? <details className="todo-source"><summary>本处上下文</summary>
    {previous && <p>前文：{previous}</p>}{next && <p>后文：{next}</p>}
  </details> : null;
}

function MissingMinutesSource({ minutes, index, repeatedSource, manualLines, groupHeld, onBind }: { minutes: string; index: number; repeatedSource?: string; manualLines: number[]; groupHeld: boolean; onBind: (quote: string, position: MinutesPosition) => void }) {
  const [quote, setQuote] = useState("");
  const [pickedLine, setPickedLine] = useState<number | null>(null);
  const lines = minuteLines(minutes);
  const candidate = quote.trim();
  const offset = candidate ? minutes.indexOf(candidate) : -1;
  const ambiguous = offset !== -1 && Boolean(locateMinutesQuote(minutes, candidate).repeatedSource);
  const explicit = pickedLine !== null && candidate && lines[pickedLine - 1]?.trim() === candidate;
  const first = explicit ? pickedLine : offset >= 0 && !ambiguous ? minuteLines(minutes.slice(0, offset)).length : null;
  const position = first === null ? null : {first, last: first + minuteLines(candidate).length - 1};
  const held = groupHeld || (position && manualLines.some(line => containsLine(position,line)));
  return <details className="todo-source"><summary>{repeatedSource ? "原句有多处 · 选择出处" : "未定位到原句 · 查看纪要"}</summary>
    {repeatedSource && <blockquote>{repeatedSource}</blockquote>}
    <fieldset className="todo-source-lines"><legend>选择一行原文</legend>{lines.map((raw, i) => raw.trim() && <label key={i}>
      <input type="radio" name={`source-line-${index}`} checked={pickedLine === i + 1} disabled={raw.trim().length > 600} onChange={() => { setPickedLine(i + 1); setQuote(raw.trim()); }}/><span>第 {i + 1} 行：{raw.trim()}</span>
    </label>)}</fieldset>
    <details><summary>引用其中一段</summary><textarea aria-label={`待办 ${index + 1} 的原文片段`} placeholder="粘贴连续的纪要原文，最多 600 字" maxLength={600} value={quote} onChange={event => { setPickedLine(null); setQuote(event.target.value); }}/></details>
    <button type="button" disabled={!candidate || candidate.length > 600 || !position || !!held} onClick={() => { if (position && !held) onBind(candidate, position); }}>采用所选原文并纳入</button>
    {held && <span role="status">原文已由你记为人工跟进。</span>}
    {candidate && offset === -1 && <span role="status">纪要中没有这段连续原文。</span>}
    {ambiguous && !explicit && <span role="status">这段话出现不止一次。请选择对应的原文行，或补上相邻原文。</span>}
  </details>;
}

// A fresh to-do list starts blank; presets are only filled in when the user asks for them.
const EMPTY_ENTRIES = (): Entry[] => BATCH_EXAMPLES.map(() => ({ instruction: "", key: "" }));

// Compare names only; never use this browser hint to choose evidence for a Run.
const catalogSuffix = /\.[a-z0-9]{1,8}$/i;
function unlistedTitles(instruction: string, files?: readonly { display_label: string }[]) {
  if (!files) return [];
  const named = Array.from(instruction.matchAll(/从\s*《([^《》\r\n]{1,120})》\s*(?:中\s*)?(?:摘录|核对|提取|整理)/g), m => m[1].trim());
  const normalize = (s: string) => s.normalize("NFC").toLowerCase();
  return [...new Set(named)].filter(name => name && !files.some(({ display_label }) => {
    const file = normalize(display_label), wanted = normalize(name);
    return file === wanted || (!catalogSuffix.test(wanted) && file.replace(catalogSuffix, "") === wanted);
  }));
}

export function TodoBatch({ apiBase, headers, normalize, runs, onCreated, onOpen, onLock, onSwitchSolo, seed, minutesIntake, catalogFiles }: {
  apiBase: string; headers: Record<string, string>; normalize: (value: unknown) => HarnessRun | null;
  runs: HarnessRun[]; onCreated: (run: HarnessRun) => void; onOpen: (run: HarnessRun) => void;
  onLock: (locked: boolean) => void; onSwitchSolo?: () => void; seed?: MinutesSeed | null;
  minutesIntake?: ReactNode;
  catalogFiles?: readonly { display_label: string }[];
}) {
  const [entries, setEntries] = useState<Entry[]>(() => entriesFromSeed(seed));
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [viewMode, setViewMode] = useState<"todos" | "officeval">(seed ? "todos" : "officeval");
  const [exampleSet, setExampleSet] = useState(DEFAULT_TODO_SET);
  const [openTrees, setOpenTrees] = useState(() => new Set([0]));
  const [manualLines, setManualLines] = useState<number[]>([]);
  const [jump, setJump] = useState<(JudgmentJump & { runId: string }) | null>(null);
  const pending = useRef(false);
  const seededId = useRef<number | null>(seed?.id ?? null);
  useEffect(() => {
    if (!seed || seededId.current === seed.id || submitted) return;
    seededId.current = seed.id;
    setManualLines([]);
    setEntries(entriesFromSeed(seed));
    setViewMode("todos");
  }, [seed, submitted]);
  const unknown = entries.some(entry => Boolean(entry.error));
  const isMinutes = seed && (!entries.length || entries.some(entry => entry.source !== undefined));
  const lines = isMinutes ? minuteLines(seed.minutes) : [];
  const positions = (quotes: string[]) => seed ? quotes.flatMap(q => quotePosition(seed.minutes, q) ?? []) : [];
  const entryPositions = entries.map(entry => [
    ...(entry.manualSource ? [entry.manualSource] : positions(entry.source ? [entry.source] : [])),
    ...positions(entry.members ?? []),
  ]);
  const notePositions = positions((seed?.human_followups ?? []).flatMap(note => note.quotes));
  const heldEntries = entryPositions.map(ranges => ranges.some(pos => manualLines.some(n => containsLine(pos, n))));
  const selected = entries.filter((entry, i) => entry.included !== false && !heldEntries[i]);
  const startLabel = seed?.listed_actions && entries.some(entry => entry.source !== undefined) ? `开始所选待办（${selected.length}）`
    : seed?.human_followups?.length && entries.some(entry => entry.source !== undefined) ? `开始只读待办（${selected.length}）`
    : selected.length === entries.length ? "开始全部待办" : `开始所选待办（${selected.length}）`;
  function cannotAdd(line: number) {
    if (manualLines.includes(line) || notePositions.some(pos => containsLine(pos, line))) return "这行已有人工跟进记录。";
    const i = entryPositions.findIndex((ranges, index) => entries[index].included === true && ranges.some(pos => containsLine(pos, line)));
    return i < 0 ? "" : `这行已纳入待办 ${i + 1}。请先取消勾选，再记为人工跟进。`;
  }
  useEffect(() => { onLock(busy || unknown); }, [busy, unknown, onLock]);
  useEffect(() => () => onLock(false), [onLock]);

  async function start() {
    if (pending.current || !selected.length || selected.some(entry => entry.instruction.trim().length < 3)) return;
    pending.current = true;
    setBusy(true);
    setSubmitted(true);
    const next = selected.map(entry => ({ ...entry, key: entry.key || crypto.randomUUID() }));
    setEntries(next);
    // Each accepted POST starts its own server task immediately. The next POST
    // does not wait for that task's model work; retries retain the exact payload.
    for (let index = 0; index < next.length; index++) {
      if (next[index].runId) continue;
      try {
        const response = await fetch(`${apiBase}/v1/harness/runs`, {
          method: "POST", headers, signal: AbortSignal.timeout(20000),
          body: JSON.stringify({ instruction: next[index].instruction, idempotency_key: next[index].key,
            output_preference: "analysis_only", execution_policy: "automatic_readonly",
            escalation_gate: "invariant_gate", ...simulatedBody(),
            loop: { max_rounds: 24, max_files_per_round: 24, max_model_calls: 60, deadline_seconds: 14400 } }),
        });
        if (!response.ok) throw new Error(`启动未确认（HTTP ${response.status}）`);
        const value = normalize((await response.json()).run);
        if (!value) throw new Error("启动回执无法读取");
        next[index] = { ...next[index], runId: value.run_id, error: undefined };
        onCreated(value);
      } catch (error) {
        next[index] = { ...next[index], error: error instanceof Error ? error.message : "启动结果未知" };
      }
      setEntries(next.map(entry => ({ ...entry })));
    }
    pending.current = false;
    setBusy(false);
  }

  const completedCount = entries.filter(entry => {
    const run = runs.find(item => item.run_id === entry.runId);
    return run && todoSummary(run).complete;
  }).length;
  const decisions = submitted ? entries.flatMap((entry, index) => {
    const run = runs.find(item => item.run_id === entry.runId);
    return run?.workflow?.nodes.filter(isPendingJudgment).map(node => ({index, runId: run.run_id, node})) ?? [];
  }) : [];
  const humanNotes = seed?.human_followups?.map((note, i) =>
    <details className="todo-source" key={i}><summary>跟进线索 {i + 1} · 纪要原话</summary>
      {note.quotes.map(quote => <blockquote key={quote}>{quote}</blockquote>)}</details>) ?? [];
  return <section className="todo-batch" aria-label="多任务待办">
    <header><div><span>自适应执行 · 零参数不变量门控</span><div className="todo-title-row"><h1>{viewMode === "officeval" ? "OmegaUse-OfficeVal 真实文档实战" : "多任务待办"}</h1><div className="todo-view-tabs" role="tablist" aria-label="Demo 2 视图切换"><button type="button" role="tab" aria-selected={viewMode === "officeval"} onClick={() => setViewMode("officeval")}>真实文档实战</button><button type="button" role="tab" aria-selected={viewMode === "todos"} onClick={() => setViewMode("todos")}>会议待办</button></div>{!submitted && viewMode === "todos" && onSwitchSolo && <button type="button" className="mode-switch" disabled={busy || unknown} onClick={onSwitchSolo} title="切换到单任务"><IconArrowsExchange aria-hidden="true"/>切换单任务模式</button>}</div></div>{viewMode === "todos" && <><span className="todo-total">{submitted ? `${completedCount} / ${entries.length} 项已完成` : `${entries.length} 项待办`}</span>{!submitted && <div className="todo-preset"><label>待办示例<select aria-label="待办示例" value={exampleSet} onChange={event => setExampleSet(Number(event.target.value))}>{OFFICE_TODO_SETS.map((set, index) => <option key={set.name} value={index}>{set.name}</option>)}</select></label><button type="button" className="todo-fill" disabled={busy} onClick={() => setEntries(OFFICE_TODO_SETS[exampleSet].instructions.map(instruction => ({ instruction, key: "" })))}><IconWand aria-hidden="true"/>填入示例</button></div>}</>}</header>
    {viewMode === "officeval" ? <OfficeValShowcase apiBase={apiBase} /> : <>
    {decisions.length > 0 && <nav aria-label="本批待判断的问题" className="todo-decisions">
      <strong>待你判断 · {decisions.length} 个问题</strong>
      <ul>{decisions.map(({index, runId, node}) => <li key={runId + ":" + node.node_id}>
        <button type="button" onClick={event => {
          setOpenTrees(current => new Set(current).add(index));
          setJump({runId, nodeId:node.node_id, trigger:event.currentTarget});
        }}><span>待办 {index + 1}</span>{node.label}<IconChevronRight aria-hidden="true"/></button>
      </li>)}</ul>
    </nav>}
    {seed && !submitted && entries.some(entry => entry.source !== undefined) && <p className="todo-seed-note" role="status"><IconFileText aria-hidden="true"/><span>{seed.listed_actions ? `从纪要待办段导入 ${entries.length} 项` : `已从会议纪要拆出 ${entries.length} 项待办 · ${seed.method === "rules" ? "规则拆分" : "模型拆分"}`} · 已选 {selected.length} 项，待确认</span></p>}
    {seed && !submitted && (!entries.length || entries.some(entry => entry.source !== undefined)) && <details className="todo-source"><summary>对照完整会议纪要</summary><blockquote style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{seed.minutes}</blockquote></details>}
    {isMinutes && !!seed.deferred_checks?.length && <section aria-label="届时核对" className="todo-human-notes">
      <h2>届时核对 · {seed.deferred_checks.length} 项</h2>
      <p>不在本次启动范围，不会自动预约执行。</p>
      {seed.deferred_checks.map((check, i) => <details key={i} className="todo-source">
        <summary>{check.trigger_quote} · {check.topic_quote}</summary>
        <blockquote>{check.source_quote}</blockquote>
      </details>)}
    </section>}
    {isMinutes && seed.listed_transcript && <p className="todo-seed-note">本次仅按纪要中的待办列项，未与逐字稿对照。</p>}
    {isMinutes && !!seed.listed_review?.length && <section aria-label="未纳入执行的纪要条目" className="todo-human-notes">
      <h2>未纳入执行 · {seed.listed_review.length} 项</h2>
      {seed.listed_review.map((row, index) => <details key={index} className="todo-source">
        <summary>{reviewLabels[row.reason]}</summary><blockquote>{row.source_quote}</blockquote>
      </details>)}
    </section>}
    {seed?.correction_quote && entries.some(entry => entry.source !== undefined) && <details className="todo-source"><summary>会末更正原文</summary><blockquote>{seed.correction_quote}</blockquote></details>}
    {isMinutes && !submitted && <ManualFollowupPicker key={seed.id} minutes={seed.minutes} reason={cannotAdd} onAdd={n => {
      if (lines[n-1]?.trim() && !cannotAdd(n)) setManualLines(previous => previous.includes(n) ? previous : [...previous, n]);
    }}/>}
    {isMinutes && humanNotes.length + manualLines.length > 0 && <section aria-label="人工跟进线索" className="todo-human-notes">
      <h2>留给人跟进 · {humanNotes.length + manualLines.length} 项</h2>
      <p>仅供核对，不提交给 Agent。{entries.length === 0 && "本次没有可启动的只读待办。"}</p>
      {!!manualLines.length && <p>人工补记仅在本页保留。</p>}
      {manualLines.map(n => <details key={n} className="todo-source"><summary>人工补记 · 第 {n} 行</summary>
        <blockquote>{lines[n-1]}</blockquote><MinutesContext minutes={seed.minutes} position={{first:n,last:n}}/>
        {!submitted && <button type="button" aria-label={`撤回第 ${n} 行人工补记`} title="撤回此条人工补记" onClick={() => setManualLines(previous => previous.filter(line => line !== n))}><IconArrowBackUp size={17} aria-hidden="true"/></button>}
      </details>)}
      {humanNotes.slice(0, 3)}
      {humanNotes.length > 3 && <details className="todo-source"><summary>其余 {humanNotes.length - 3} 条人工线索</summary>
        {humanNotes.slice(3)}</details>}
    </section>}
    {!submitted && entries.length > 0 && entries.every(entry => !entry.instruction.trim()) && minutesIntake}
    <ol>{entries.map((entry, index) => {
      const run = runs.find(item => item.run_id === entry.runId);
      const summary = run ? todoSummary(run) : null;
      const completed = summary?.complete;
      const status = entry.error || (!entry.runId ? "尚未启动" : !summary ? "已受理，正在读取进展" : summary.status);
      const title = entry.title?.trim() || entry.instruction.trim().split(/[。\n]/)[0].slice(0, 60) || `待办 ${index + 1}`;
      const unlisted = !submitted && entry.source !== undefined ? unlistedTitles(entry.instruction, catalogFiles) : [];
      const importedPosition = seed?.listed_actions && entry.source ? quotePosition(seed.minutes, entry.source) : undefined;
      return <li key={index}>
        <div className="todo-number">{completed ? <IconCheck aria-hidden="true"/> : index + 1}</div>
        <div className="todo-body">{submitted ? <div className="todo-row-head">
          <button type="button" className="todo-tree-toggle" aria-expanded={!!run?.workflow && openTrees.has(index)} aria-controls={run?.workflow && openTrees.has(index) ? `todo-tree-${index}` : undefined} disabled={!run?.workflow} title={run?.workflow ? (openTrees.has(index) ? "收起流程" : "展开流程") : "流程生成中"}
            onClick={() => { if (jump && jump.runId === entry.runId) setJump(null); setOpenTrees(current => { const next = new Set(current); if (next.has(index)) next.delete(index); else next.add(index); return next; }); }}><IconChevronDown aria-hidden="true"/><h2>{title}</h2></button>
          {run?.workflow && <span className="todo-agents" aria-label={`委派了 ${run.workflow.state.delegated_count} 个 Agent，共 ${run.workflow.state.agent_count} 个`} title={`主 Agent + ${run.workflow.state.delegated_count} 个委派 Agent`}><IconRobot aria-hidden="true"/><em>×{run.workflow.state.agent_count}</em></span>}
        </div> : <label htmlFor={`todo-${index}`}>{title}</label>}
          {submitted && run?.workflow && openTrees.has(index) && <div id={`todo-tree-${index}`} className="todo-tree"><WorkflowTree graph={run.workflow} compact title="这项待办的流程" endedWithoutDelivery={run.status === "completed" && !completed} judgmentJump={jump?.runId === run.run_id ? jump : null} clearJump={() => setJump(null)}/></div>}
          {!submitted && entry.source !== undefined && <label className="todo-include"><input type="checkbox" aria-label={`纳入待办 ${index + 1}`} checked={entry.included === true && !heldEntries[index]} disabled={!entry.source.trim() || heldEntries[index]} onChange={event => setEntries(current => current.map((item, pos) => pos === index ? {...item, included: event.target.checked} : item))}/>{heldEntries[index] ? "原文已补记为人工跟进" : entry.proposal ? "会议建议 · 采纳为只读待办" : "纳入本次执行"}</label>}
          {entry.source && <details className="todo-source"><summary>{entry.members?.length
            ? (entry.instruction === entry.originalInstruction ? "合交范围" : "已编辑 · 原纪要合交范围") + ` · ${entry.members.length} 项`
            : entry.manualSource ? "人工选取的纪要原句" : importedPosition ? `待办原句 · ${lineLabel(importedPosition)}${entry.instruction !== entry.originalInstruction ? " · 指令已编辑" : ""}` : "拆分时的纪要原句"}</summary>
            <blockquote>{entry.source}</blockquote>
            {entry.manualSource && <p className="todo-source-position">拆分时的纪要 · {lineLabel(entry.manualSource)}{!submitted && <button type="button" aria-label="撤回选句" title="撤回选句" onClick={() => setEntries(current => current.map((item, pos) => pos === index ? {...item, source: "", included: false, manualSource: undefined} : item))}><IconArrowBackUp aria-hidden="true" size={17}/></button>}</p>}
            {entry.manualSource && seed && <MinutesContext minutes={seed.minutes} position={entry.manualSource}/>}
            {!!entry.members?.length && <ol className="todo-member-quotes" aria-label="拆分时的成员原句">{entry.members.map(q=><li key={q}>{q}</li>)}</ol>}
          </details>}
          {!submitted && seed && entry.source !== undefined && !entry.source.trim() && <MissingMinutesSource key={seed.id} minutes={seed.minutes} index={index} repeatedSource={entry.repeatedSource} manualLines={manualLines} groupHeld={heldEntries[index]} onBind={(source, position) => setEntries(current => current.map((item, pos) => pos === index ? {...item, source, included: true, manualSource: position} : item))}/>}
          {!submitted && <textarea id={`todo-${index}`} aria-label={`待办 ${index + 1}`} aria-describedby={unlisted.length ? `todo-unlisted-${index}` : undefined} placeholder="输入待办内容" value={entry.instruction} maxLength={2000} onChange={event => setEntries(current => current.map((item, position) => position === index ? { ...item, title: undefined, instruction: event.target.value, included: seed?.listed_actions && item.source !== undefined ? false : item.included } : item))}/>}
          {!!unlisted.length && <p className="todo-unlisted" id={`todo-unlisted-${index}`}>当前资料目录未列出同名文件：{unlisted.map(name => `《${name}》`).join("、")}。可核对文件名，或暂不纳入这项待办。</p>}
          {submitted && (() => {
            const gateReady = Boolean(run && (run.worker_runs.length > 0 || run.analysis_receipt?.called || ["completed", "failed", "stopped", "waiting_input"].includes(run.status)));
            const gate = run?.post_risk_assessment;
            const gateEsc = gateReady && gate?.decision === "escalate_multi_agent";
            return <div className="todo-receipt">
              <span className={`todo-pill ${completed ? "is-complete" : entry.error || summary?.concerns.length || run?.status === "waiting_input" ? "is-waiting" : "is-running"}`}>{status}{completed && summary ? ` · ${summary.findings.length} 条分析` : ""}</span>
              {summary && <span className="todo-pill is-neutral">{summary.routing}</span>}
              {gate && <span className={`todo-pill ${!gateReady ? "is-neutral" : gateEsc ? "is-escalate" : "is-complete"}`} data-testid="todo-invariant-gate">{!gateReady ? "不变量门控 · 待体检" : gateEsc ? `违背 ${gate.violation_count}/${gate.checked_count} 项 · 升级多 Agent` : `0/${gate.checked_count} 违背 · 单 Agent 放行`}</span>}
              {run && <button disabled={busy || unknown} onClick={() => onOpen(run)}>查看任务<IconChevronRight aria-hidden="true"/></button>}
            </div>;
          })()}
          {submitted && !!run?.topology_admission?.reasons.length && <details className="todo-source"><summary>分工依据</summary>
            {!!run.topology_admission.rule_trail.length && <p>本轮命中规则：{run.topology_admission.rule_trail.map(hit => `${hit.code} · ${hit.label}`).join(" → ")}</p>}
            <ul>{run.topology_admission.reasons.map((reason, i) => <li key={i}>{reason}</li>)}</ul>
            {run.post_risk_assessment && <p>零参数不变量体检（{run.post_risk_assessment.violation_count}/{run.post_risk_assessment.checked_count} 项违背）：{run.post_risk_assessment.summary}</p>}</details>}
          {summary && (summary.findings.length > 0 || summary.concerns.length > 0 || run?.status === "completed") && <div className="todo-outcome">{!summary.findings.length && <strong className="is-empty">暂无已核对结果</strong>}{summary.preview.slice(0, 1).map(item => <p key={item.id}>{item.finding?.fact_summary || item.title}</p>)}{summary.findings.length > 1 && <details className="todo-more-results"><summary>其余 {summary.findings.length - 1} 条分析</summary>{summary.findings.filter(item => item.id !== summary.preview[0]?.id).map(item => <p key={item.id}><b>{item.title}</b><br/>{item.finding?.fact_summary || item.finding?.detail}</p>)}</details>}{summary.concerns.length > 0 && <div className="todo-unfinished"><strong>未完成</strong>{summary.repair && <p>{summary.repair}</p>}<ul>{summary.concerns.map((text, i) => <li key={i}>{text}</li>)}</ul></div>}</div>}
          {submitted && <details className="todo-instruction"><summary>指令与执行记录</summary><p className="todo-original">{entry.instruction}</p>{run?.topology_admission && <p>已调用模型 {run.budget.model_calls_used} 次（按不变量收敛自动终止）</p>}</details>}
          {entry.error && <p role="alert">本项内容已锁定。重试使用原请求，不重复创建已受理任务。</p>}
        </div>
      </li>;
    })}</ol>
    <footer><details className="todo-limits"><summary>运行范围与协作机制</summary><p>基于零参数不变量门控自主权衡单 Agent 与 3-Agent 并行核验；不设人工固定轮数上限，只生成分析与验证交付，不破坏原始文件。</p></details>{entries.length > 0 && (!submitted || unknown) && <button className="todo-start" disabled={busy || !selected.length || selected.some(entry => entry.instruction.trim().length < 3)} onClick={() => void start()}>{busy ? <IconLoader2 aria-hidden="true"/> : <IconPlayerPlay aria-hidden="true"/>}{busy ? "正在提交待办" : unknown ? "重试未确认的启动" : startLabel}</button>}</footer>
    </>}
  </section>;
}
