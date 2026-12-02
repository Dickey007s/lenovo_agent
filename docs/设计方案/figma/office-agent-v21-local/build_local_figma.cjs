#!/usr/bin/env node
/**
 * Builds the local high-fidelity Office Agent Figma Desktop Plugin (`code.js`)
 * and offline 3-column interactive HTML prototype (`review.html`) from `spec.json`.
 *
 * Usage:
 *   node build_local_figma.cjs
 *   node build_local_figma.cjs --verify
 *   node build_local_figma.cjs --export-plugin <issued-manifest.json> <new-plugin-dir>
 */
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const vm = require("node:vm");

const DIR = __dirname;
const spec = JSON.parse(fs.readFileSync(path.join(DIR, "spec.json"), "utf8"));

function validateSpec(s) {
  assert(Array.isArray(s.pages) && s.pages.length === 3, "Expected 3 pages in spec");
  const allScreens = new Map();
  for (const p of s.pages) {
    assert(Array.isArray(p.screens) && p.screens.length > 0, "Empty page: " + p.id);
    for (const sc of p.screens) {
      assert(!allScreens.has(sc.id), "Duplicate screen id: " + sc.id);
      allScreens.set(sc.id, { page: p, screen: sc });
    }
  }
  for (const p of s.pages) {
    const starts = p.flowStarts || [p.flowStart];
    for (const st of starts) {
      assert(allScreens.has(st), "Missing flowStart: " + st);
    }
    for (const sc of p.screens) {
      for (const l of sc.links || []) assert(allScreens.has(l.to), `Broken link in ${sc.id} -> ${l.to}`);
      for (const lane of sc.lanes || []) assert(allScreens.has(lane.to), `Broken lane link in ${sc.id} -> ${lane.to}`);
      for (const stg of sc.stages || []) if (stg.to) assert(allScreens.has(stg.to), `Broken stage link in ${sc.id} -> ${stg.to}`);
      for (const cs of sc.cases || []) if (cs.to) assert(allScreens.has(cs.to), `Broken case link in ${sc.id} -> ${cs.to}`);
    }
  }
  return allScreens;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function generateReviewHtml(s) {
  const safeJson = JSON.stringify(s).replace(/</g, "\\u003c");
  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>${escapeHtml(s.title)} · 本地高保真交互原型</title>
<style>
  :root {
    --ink: #1f252d; --ink-soft: #485462; --muted: #697583; --line: #dde2e8;
    --paper: #ffffff; --canvas: #f4f6f8; --rail: #f7f8fa;
    --blue: #2460ed; --blue-soft: #edf4ff; --green: #18734e; --green-soft: #eaf7f0;
    --amber: #98601c; --amber-soft: #fff4e2; --red: #a4443a; --red-soft: #fff0ed;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "PingFang SC", "Microsoft YaHei UI", "Noto Sans SC", system-ui, sans-serif; background: #eef1f5; color: var(--ink); font-size: 14px; }
  .toolbar { position: sticky; top: 0; z-index: 20; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 18px; background: #18202e; color: #fff; font-size: 12px; }
  .toolbar strong { font-size: 13px; margin-right: 8px; }
  .toolbar a { color: #dbe6ff; text-decoration: none; padding: 4px 9px; border-radius: 5px; background: rgba(255,255,255,.08); }
  .toolbar a.is-active { background: var(--blue); color: #fff; font-weight: 600; }
  .stage-wrap { padding: 18px; display: flex; justify-content: center; }
  .wb { width: 1440px; max-width: 100%; min-height: 860px; background: var(--paper); border: 1px solid var(--line); border-radius: 14px; display: grid; grid-template-columns: 226px 258px minmax(0, 1fr); overflow: hidden; box-shadow: 0 8px 28px rgba(18,32,56,.08); }
  .wb.no-mid { grid-template-columns: 226px minmax(0, 1fr); }
  .rail { background: var(--rail); border-right: 1px solid var(--line); padding: 18px 12px; display: flex; flex-direction: column; gap: 12px; }
  .brand { display: flex; align-items: center; gap: 9px; font-size: 18px; font-weight: 700; padding: 2px 6px; }
  .new-btn { background: var(--blue); color: #fff; border: 0; border-radius: 6px; padding: 10px 12px; font-weight: 600; text-align: center; text-decoration: none; display: block; }
  .nav-lbl { font-size: 11px; color: var(--muted); font-weight: 700; margin-top: 4px; padding: 0 6px; }
  .nav-item { display: flex; align-items: center; gap: 8px; padding: 9px 10px; border-radius: 6px; color: var(--ink-soft); text-decoration: none; font-size: 13px; }
  .nav-item.is-active { background: var(--blue-soft); color: var(--blue); font-weight: 700; }
  .mat-box { margin-top: auto; background: var(--paper); border: 1px solid var(--line); border-radius: 10px; padding: 12px; font-size: 11px; color: var(--ink-soft); line-height: 1.6; }
  .mat-box strong { display: block; font-size: 12px; color: var(--ink); margin-bottom: 4px; }
  .mid { border-right: 1px solid var(--line); padding: 18px 12px; display: flex; flex-direction: column; gap: 10px; background: var(--paper); }
  .mid h3 { margin: 0; font-size: 15px; }
  .task-card { border: 1px solid var(--line); border-radius: 10px; padding: 11px; display: flex; flex-direction: column; gap: 6px; text-decoration: none; color: inherit; background: var(--paper); }
  .task-card.is-sel { border-color: var(--blue); background: var(--blue-soft); }
  .task-card strong { font-size: 13px; }
  .main { display: flex; flex-direction: column; min-width: 0; }
  .topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 14px 26px; border-bottom: 1px solid var(--line); font-size: 13px; color: var(--ink-soft); }
  .body { padding: 22px 26px; display: flex; flex-direction: column; gap: 16px; flex: 1; }
  .body h1 { margin: 0; font-size: 21px; line-height: 1.4; }
  .sub { margin: 0; color: var(--ink-soft); font-size: 13px; line-height: 1.6; }
  .pill { display: inline-flex; align-items: center; padding: 3px 9px; border-radius: 6px; font-size: 11px; font-weight: 600; width: fit-content; }
  .tone-blue { background: var(--blue-soft); color: var(--blue); }
  .tone-green { background: var(--green-soft); color: var(--green); }
  .tone-amber { background: var(--amber-soft); color: var(--amber); }
  .tone-red { background: var(--red-soft); color: var(--red); }
  .tone-neutral { background: var(--canvas); color: var(--ink-soft); }
  .card { border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; background: var(--paper); }
  .card.bg-amber { background: var(--amber-soft); border-color: var(--amber); }
  .card.bg-green { background: var(--green-soft); border-color: var(--green); }
  .card.bg-red { background: var(--red-soft); border-color: var(--red); }
  .card.bg-blue { background: var(--blue-soft); border-color: var(--blue); }
  .card.bg-neutral { background: var(--canvas); }
  .card-title { font-size: 14px; font-weight: 700; }
  .card-body { font-size: 13px; color: var(--ink-soft); line-height: 1.65; white-space: pre-line; }
  .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
  .stage-row { display: flex; flex-wrap: wrap; gap: 12px; }
  .stage { width: 220px; border: 1px solid var(--line); border-radius: 10px; padding: 11px 13px; text-decoration: none; color: inherit; }
  .stage.st-done { background: var(--green-soft); border-color: var(--green); }
  .stage.st-waiting { background: var(--amber-soft); border-color: var(--amber); }
  .stage.st-blocked { background: var(--red-soft); border-color: var(--red); }
  .stage.st-pending { background: var(--canvas); }
  .ev-quote { background: var(--blue-soft); padding: 10px 12px; border-radius: 6px; font-size: 13px; line-height: 1.6; }
  .tabs { display: flex; gap: 6px; }
  .tab { padding: 5px 11px; border-radius: 6px; font-size: 12px; background: var(--canvas); color: var(--ink-soft); text-decoration: none; }
  .tab.is-on { background: var(--blue-soft); color: var(--blue); font-weight: 700; }
  .actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 4px; }
  .btn { display: inline-flex; align-items: center; padding: 9px 14px; border-radius: 6px; font-size: 13px; font-weight: 600; text-decoration: none; border: 1px solid transparent; }
  .btn-primary { background: var(--blue); color: #fff; }
  .btn-secondary { background: var(--paper); color: var(--ink); border-color: var(--line); }
  .btn-subtle { background: var(--blue-soft); color: var(--blue); }
  .btn-disabled { background: var(--canvas); color: var(--muted); border-color: var(--line); }
  .factor-row { display: grid; grid-template-columns: 110px 250px 1fr 80px; gap: 10px; align-items: center; padding: 9px 12px; border-radius: 6px; background: var(--canvas); font-size: 13px; }
  .factor-row.is-drv { background: var(--amber-soft); }
  .phones { display: flex; flex-wrap: wrap; gap: 24px; justify-content: center; }
  .phone { width: 390px; min-height: 820px; border: 6px solid var(--ink); border-radius: 16px; padding: 16px; background: var(--paper); display: flex; flex-direction: column; gap: 12px; }
  .matrix-row { display: grid; grid-template-columns: 140px 84px 330px 1fr; gap: 12px; align-items: center; padding: 12px 14px; background: var(--canvas); border: 1px solid var(--line); border-radius: 10px; font-size: 13px; }
  .foot { margin-top: auto; padding: 12px 26px; border-top: 1px solid var(--line); background: var(--rail); font-size: 12px; color: var(--muted); }
  @media (max-width: 960px) { .wb, .wb.no-mid { grid-template-columns: 1fr; } .rail, .mid { border-right: 0; border-bottom: 1px solid var(--line); } .grid-2, .grid-3, .grid-4, .factor-row, .matrix-row { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="toolbar" id="toolbar"></div>
<div class="stage-wrap" id="stage"></div>
<script id="spec-data" type="application/json">${safeJson}</script>
<script>
const SPEC = JSON.parse(document.getElementById("spec-data").textContent);
const ALL = new Map();
for (const p of SPEC.pages) for (const sc of p.screens) ALL.set(sc.id, { page: p, screen: sc });

function pill(tone, text) {
  return '<span class="pill tone-' + (tone || 'neutral') + '">' + esc(text) + '</span>';
}
function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function renderToolbar(curId) {
  const links = [];
  for (const p of SPEC.pages) {
    for (const sc of p.screens) {
      links.push('<a href="#' + sc.id + '" class="' + (sc.id === curId ? 'is-active' : '') + '">' + esc(sc.figNo) + '</a>');
    }
  }
  document.getElementById("toolbar").innerHTML = '<strong>' + esc(SPEC.brand) + ' · 本地高保真原型 (15 屏)</strong>' + links.join("");
}
function renderScreen(id) {
  const hit = ALL.get(id) || ALL.get("fig4_entry");
  const sc = hit.screen;
  renderToolbar(sc.id);
  const stage = document.getElementById("stage");
  if (sc.mobileShowcase) {
    const phonesHtml = sc.phones.map(ph =>
      '<div class="phone"><div style="display:flex;justify-content:space-between;align-items:center"><small>' + esc(ph.step) + '</small>' + pill(ph.tone, ph.badge) + '</div>' +
      '<strong>' + esc(ph.title) + '</strong>' +
      ph.blocks.map(b => '<div class="card bg-' + b.tone + '"><div class="card-title">' + esc(b.title) + '</div><div class="card-body">' + esc(b.body) + '</div></div>').join("") +
      (ph.footerBtns ? ph.footerBtns.map((t,i) => '<span class="btn ' + (i===0?'btn-disabled':'btn-secondary') + '" style="justify-content:center">' + esc(t) + '</span>').join("") : '') +
      '</div>'
    ).join("");
    stage.innerHTML = '<div style="width:1298px;max-width:100%;background:#f4f6f8;border:1px solid #dde2e8;border-radius:14px;padding:24px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px"><h2 style="margin:0">' + esc(sc.heading) + '</h2>' +
      sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div><div class="phones">' + phonesHtml + '</div></div>';
    return;
  }
  if (sc.matrix) {
    stage.innerHTML = '<div style="width:1440px;max-width:100%;background:#fff;border:1px solid #dde2e8;border-radius:14px;padding:24px;display:flex;flex-direction:column;gap:12px"><div style="display:flex;justify-content:space-between;align-items:center"><h2 style="margin:0">' + esc(sc.heading) + '</h2>' +
      sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div>' +
      sc.rows.map(r => '<div class="matrix-row">' + pill(r.tone, r.level) + pill("blue", r.al) + '<strong>' + esc(r.trigger) + '</strong><span>' + esc(r.ui) + '</span></div>').join("") + '</div>';
    return;
  }
  const navTargets = ["fig4_entry", "fig10_minutes", "fig14_entry"];
  const railHtml = '<aside class="rail"><div class="brand"><svg width="24" height="24" viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="20" rx="5" fill="#2460ed"/><path d="M8 12.5l2.8 2.8L16.5 9" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round"/></svg>' + esc(SPEC.brand) + '</div>' +
    '<a class="new-btn" href="#fig4_entry">+ 新建任务</a>' +
    '<div class="nav-lbl">协作工作区</div>' +
    SPEC.workspaces.map((w, i) => '<a class="nav-item ' + (i===sc.activeWorkspace?'is-active':'') + '" href="#' + navTargets[i] + '">' + esc(w) + '</a>').join("") +
    '<div class="mat-box"><strong>共享资料库 · ' + SPEC.materials.total + ' 份只读原件</strong>' + SPEC.materials.folders.map(f => '<div>' + esc(f) + '</div>').join("") + '</div></aside>';

  const midHtml = sc.tasks ? '<section class="mid"><h3>任务列表</h3>' + sc.tasks.map((t, i) =>
    '<a class="task-card ' + (i===sc.selectedTask?'is-sel':'') + '" href="#fig5_stop"><strong>' + esc(t.title) + '</strong>' + pill(t.tone, t.badge) + '</a>'
  ).join("") + '</section>' : '';

  let bodyHtml = '';
  if (sc.demo2Tabs) {
    bodyHtml += '<div class="tabs">' + sc.demo2Tabs.map(t => {
      const active = t.endsWith("*");
      const lbl = t.replace(/\\*$/, "");
      const to = lbl.includes("实战") ? "fig12a_fastpath" : "fig10_minutes";
      return '<a class="tab ' + (active ? 'is-on' : '') + '" href="#' + to + '">' + esc(lbl) + '</a>';
    }).join("") + '</div>';
  }
  bodyHtml += '<h1>' + esc(sc.heading) + '</h1>';
  if (sc.subtitle) bodyHtml += '<p class="sub">' + esc(sc.subtitle) + '</p>';
  if (sc.prompt) bodyHtml += '<div class="card bg-blue"><div class="card-body">' + esc(sc.prompt) + '</div></div>';
  if (sc.presets) bodyHtml += '<div class="grid-3">' + sc.presets.map(p => '<div class="card bg-neutral">' + pill(p.tone, p.tag) + '<div class="card-title">' + esc(p.title) + '</div><div class="card-body">' + esc(p.desc) + '</div></div>').join("") + '</div>';
  if (sc.stages) bodyHtml += '<div class="stage-row">' + sc.stages.map(st => '<a class="stage st-' + st.state + '" href="#' + (st.to || sc.id) + '"><div style="display:flex;justify-content:space-between"><strong>' + esc(st.title) + '</strong>' + pill("neutral", st.risk) + '</div><small>' + esc(st.status) + '</small></a>').join("") + '</div>';
  if (sc.lanes) bodyHtml += sc.lanes.map(ln => '<div class="card" style="border-color:var(--' + ln.tone + ')"><div style="display:flex;align-items:center;gap:10px"><strong>' + esc(ln.title) + '</strong>' + pill(ln.tone, ln.badge) + '</div><div class="card-body">' + esc(ln.summary) + '</div>' +
    (sc.folded ? '' : '<div class="stage-row">' + ln.steps.map(st => '<div class="stage st-' + st.state + '"><div style="display:flex;justify-content:space-between"><strong>' + esc(st.title) + '</strong>' + pill("neutral", st.risk) + '</div><small>' + esc(st.status) + '</small></div>').join("") + '</div>') +
    '<div><a class="btn btn-secondary" href="#' + ln.to + '">' + esc(ln.cta) + '</a></div></div>').join("");
  if (sc.columns) bodyHtml += '<div class="' + (sc.columns.length===4?'grid-4':sc.columns.length===3?'grid-3':'grid-2') + '">' + sc.columns.map(c => '<div class="card bg-' + c.tone + '"><div class="card-title">' + esc(c.title) + '</div><div class="card-body">' + esc(c.body) + '</div></div>').join("") + '</div>';
  if (sc.cases) bodyHtml += sc.cases.map(cs => '<a class="card" style="text-decoration:none;color:inherit" href="#' + (cs.to || sc.id) + '"><div style="display:flex;align-items:center;gap:10px">' + pill(cs.tone, cs.badge) + '<strong>' + esc(cs.title) + '</strong></div><div class="card-body">为什么是这一档：' + esc(cs.why) + '</div></a>').join("");
  if (sc.factors) bodyHtml += '<div class="card">' + sc.factors.map(f => '<div class="factor-row ' + (f.driver?'is-drv':'') + '"><strong>' + esc(f.factor) + '</strong><span>' + esc(f.val) + '</span><span>' + esc(f.basis) + '</span>' + pill(f.driver?'amber':'neutral', '下限 ' + f.floor) + '</div>').join("") + '</div>';
  if (sc.formula) bodyHtml += '<div class="card bg-blue"><div class="card-title">' + esc(sc.formula) + '</div></div>';
  if (sc.checks) bodyHtml += '<div class="card bg-amber">' + sc.checks.map(ck => '<div>' + esc(ck) + '</div>').join("") + '</div>';
  if (sc.cards) bodyHtml += sc.cards.map(cd => '<div class="card bg-' + cd.tone + '">' + pill(cd.tone, cd.badge) + '<div class="card-title">' + esc(cd.title) + '</div><div class="card-body">' + esc(cd.body) + '</div></div>').join("");
  if (sc.evidence) bodyHtml += '<div class="grid-2">' + sc.evidence.map(ev => '<div class="card"><div><strong>' + esc(ev.source) + '</strong> <small style="color:var(--blue)">' + esc(ev.locator) + '</small></div><div class="ev-quote">' + esc(ev.excerpt) + '</div></div>').join("") + '</div>';
  if (sc.links) bodyHtml += '<div class="actions">' + sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div>';

  stage.innerHTML = '<div class="wb ' + (sc.tasks ? '' : 'no-mid') + '">' + railHtml + midHtml +
    '<main class="main"><header class="topbar"><span>' + esc(sc.breadcrumb) + '</span>' + pill(sc.statusTone, sc.statusText) + '</header>' +
    '<div class="body">' + bodyHtml + '</div><footer class="foot">只读沙箱边界：所有外部写操作需人确认 · 模型锁定 deepseek-v4.1-flash</footer></main></div>';
}

window.addEventListener("hashchange", () => renderScreen(location.hash.slice(1)));
renderScreen(location.hash.slice(1) || "fig4_entry");
</script>
</body>
</html>`;
}

function generateFigmaPluginCode(s) {
  const safeSpec = JSON.stringify(s);
  return `// Local Figma Desktop Development Plugin (zero cloud MCP quota).
// Generates 3 pages, Design Tokens, reusable Components, 15 high-fidelity frames, and Prototype flows.
(async () => {
  const SPEC = ${safeSpec};
  const created = [];
  const palette = {
    "color/bg/canvas": "#F4F6F8",
    "color/bg/paper": "#FFFFFF",
    "color/bg/rail": "#F7F8FA",
    "color/text/ink": "#1F252D",
    "color/text/secondary": "#485462",
    "color/text/muted": "#697583",
    "color/border/subtle": "#DDE2E8",
    "color/brand/blue": "#2460ED",
    "color/brand/blue-soft": "#EDF4FF",
    "color/semantic/green": "#18734E",
    "color/semantic/green-soft": "#EAF7F0",
    "color/semantic/amber": "#98601C",
    "color/semantic/amber-soft": "#FFF4E2",
    "color/semantic/red": "#A4443A",
    "color/semantic/red-soft": "#FFF0ED",
    "color/white": "#FFFFFF"
  };
  const hexRgb = hex => {
    const h = hex.replace("#", "");
    return { r: parseInt(h.slice(0, 2), 16) / 255, g: parseInt(h.slice(2, 4), 16) / 255, b: parseInt(h.slice(4, 6), 16) / 255 };
  };
  const solid = hex => [{ type: "SOLID", color: hexRgb(hex) }];
  const toneMap = {
    blue: ["color/brand/blue-soft", "color/brand/blue"],
    green: ["color/semantic/green-soft", "color/semantic/green"],
    amber: ["color/semantic/amber-soft", "color/semantic/amber"],
    red: ["color/semantic/red-soft", "color/semantic/red"],
    neutral: ["color/bg/canvas", "color/text/secondary"],
  };

  try {
    const prefix = "办公 Agent v2.1 / ";
    if (figma.currentPage.children.some(n => n.name && n.name.startsWith(prefix))) {
      figma.closePlugin("当前页已存在本组高保真画板，未重复覆盖。");
      return;
    }

    const available = await figma.listAvailableFontsAsync();
    const family = ["PingFang SC", "Noto Sans SC", "Microsoft YaHei UI", "Microsoft YaHei", "Source Han Sans CN", "Inter"]
      .find(f => available.some(a => a.fontName.family === f && a.fontName.style === "Regular"));
    if (!family) throw Error("未找到可用中文字体");
    const styles = available.filter(a => a.fontName.family === family).map(a => a.fontName.style);
    const fontReg = { family, style: "Regular" };
    const fontBold = { family, style: styles.find(x => ["Bold", "SemiBold", "Semi Bold", "Medium"].includes(x)) || "Regular" };
    await Promise.all([figma.loadFontAsync(fontReg), figma.loadFontAsync(fontBold)]);

    // Local Variables
    const coll = figma.variables.createVariableCollection("Office Agent Local Tokens");
    const modeId = coll.modes[0].modeId;
    coll.renameMode(modeId, "Default");
    const vars = {};
    for (const [k, hex] of Object.entries(palette)) {
      if (k === "color/white") continue;
      const v = figma.variables.createVariable(k, coll, "COLOR");
      const rgb = hexRgb(hex);
      v.setValueForMode(modeId, { r: rgb.r, g: rgb.g, b: rgb.b, a: 1 });
      v.scopes = k.includes("text") ? ["TEXT_FILL"] : k.includes("border") ? ["STROKE_COLOR"] : ["FRAME_FILL", "SHAPE_FILL"];
      vars[k] = v;
    }
    const bound = key => vars[key]
      ? [figma.variables.setBoundVariableForPaint({ type: "SOLID", color: { r: 0, g: 0, b: 0 } }, "color", vars[key])]
      : solid(palette[key]);

    function autoFrame(parent, dir, name, spacing, padX, padY) {
      const f = figma.createFrame();
      f.name = name;
      f.layoutMode = dir;
      f.primaryAxisSizingMode = "AUTO";
      f.counterAxisSizingMode = "AUTO";
      f.itemSpacing = spacing;
      f.paddingLeft = f.paddingRight = padX;
      f.paddingTop = f.paddingBottom = padY;
      if (parent) parent.appendChild(f); else created.push(f);
      return f;
    }
    function addText(parent, name, text, size, colorKey, bold) {
      const t = figma.createText();
      t.name = name;
      t.fontName = bold ? fontBold : fontReg;
      t.fontSize = size;
      t.characters = text;
      t.fills = bound(colorKey);
      parent.appendChild(t);
      return t;
    }
    function addWrap(parent, name, text, size, colorKey, bold, w) {
      const t = figma.createText();
      t.name = name;
      t.fontName = bold ? fontBold : fontReg;
      t.fontSize = size;
      t.fills = bound(colorKey);
      parent.appendChild(t);
      t.textAutoResize = "HEIGHT";
      t.layoutSizingHorizontal = "FIXED";
      t.resize(w, Math.max(t.height, 18));
      t.characters = text;
      return t;
    }

    // Master Components placed on Page 1
    const page1 = figma.currentPage;
    const compTray = autoFrame(null, "HORIZONTAL", prefix + "00 Master Components", 16, 20, 20);
    compTray.x = 0; compTray.y = 0;
    compTray.fills = bound("color/bg/paper");
    compTray.strokes = bound("color/border/subtle");
    compTray.strokeWeight = 1;
    compTray.cornerRadius = 10;

    const badgeVariants = [];
    for (const [tone, [bgK, fgK]] of Object.entries(toneMap)) {
      const c = figma.createComponent();
      c.name = "tone=" + tone;
      c.layoutMode = "HORIZONTAL";
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "AUTO";
      c.paddingLeft = c.paddingRight = 10;
      c.paddingTop = c.paddingBottom = 4;
      c.cornerRadius = 6;
      c.fills = bound(bgK);
      addText(c, "Label", "状态", 11, fgK, true);
      badgeVariants.push(c);
    }
    const badgeSet = figma.combineAsVariants(badgeVariants, compTray);
    badgeSet.name = "StatusBadge";
    badgeVariants.forEach((v, i) => { v.x = 12 + i * 74; v.y = 12; });
    badgeSet.resizeWithoutConstraints(400, 48);
    const badgeKey = badgeSet.addComponentProperty("Label", "TEXT", "状态");
    for (const v of badgeSet.children) v.findOne(n => n.type === "TEXT").componentPropertyReferences = { characters: badgeKey };

    const btnVariants = [];
    for (const [variant, bgK, stK, fgK] of [
      ["primary", "color/brand/blue", null, "color/white"],
      ["secondary", "color/bg/paper", "color/border/subtle", "color/text/ink"],
      ["subtle", "color/brand/blue-soft", null, "color/brand/blue"],
      ["disabled", "color/bg/canvas", "color/border/subtle", "color/text/muted"],
    ]) {
      const c = figma.createComponent();
      c.name = "variant=" + variant;
      c.layoutMode = "HORIZONTAL";
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "AUTO";
      c.paddingLeft = c.paddingRight = 14;
      c.paddingTop = c.paddingBottom = 9;
      c.cornerRadius = 6;
      c.fills = bound(bgK);
      if (stK) { c.strokes = bound(stK); c.strokeWeight = 1; }
      addText(c, "Label", "按钮", 13, fgK, true);
      btnVariants.push(c);
    }
    const btnSet = figma.combineAsVariants(btnVariants, compTray);
    btnSet.name = "ActionButton";
    btnVariants.forEach((v, i) => { v.x = 12 + i * 74; v.y = 12; });
    btnSet.resizeWithoutConstraints(320, 56);
    const btnKey = btnSet.addComponentProperty("Label", "TEXT", "按钮");
    for (const v of btnSet.children) v.findOne(n => n.type === "TEXT").componentPropertyReferences = { characters: btnKey };

    const stageVariants = [];
    for (const [state, bgK, fgK] of [
      ["done", "color/semantic/green-soft", "color/semantic/green"],
      ["waiting", "color/semantic/amber-soft", "color/semantic/amber"],
      ["blocked", "color/semantic/red-soft", "color/semantic/red"],
      ["pending", "color/bg/canvas", "color/text/muted"],
    ]) {
      const c = figma.createComponent();
      c.name = "state=" + state;
      c.layoutMode = "VERTICAL";
      c.resize(230, 74);
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "FIXED";
      c.itemSpacing = 6;
      c.paddingLeft = c.paddingRight = 12;
      c.paddingTop = c.paddingBottom = 10;
      c.cornerRadius = 8;
      c.fills = bound(bgK);
      c.strokes = bound(state === "pending" ? "color/border/subtle" : fgK);
      c.strokeWeight = 1;
      addText(c, "Title", "阶段", 13, "color/text/ink", true);
      addText(c, "Risk", "L1", 11, fgK, true);
      addWrap(c, "Status", "状态", 12, fgK, false, 204);
      stageVariants.push(c);
    }
    const stageSet = figma.combineAsVariants(stageVariants, compTray);
    stageSet.name = "WorkflowStageCard";
    stageVariants.forEach((v, i) => { v.x = 12 + i * 244; v.y = 12; });
    stageSet.resizeWithoutConstraints(996, 102);
    const stTitleKey = stageSet.addComponentProperty("Title", "TEXT", "阶段");
    const stRiskKey = stageSet.addComponentProperty("Risk", "TEXT", "L1");
    const stStatKey = stageSet.addComponentProperty("Status", "TEXT", "状态");
    for (const v of stageSet.children) {
      v.findOne(n => n.name === "Title").componentPropertyReferences = { characters: stTitleKey };
      v.findOne(n => n.name === "Risk").componentPropertyReferences = { characters: stRiskKey };
      v.findOne(n => n.name === "Status").componentPropertyReferences = { characters: stStatKey };
    }

    const mkBadge = (p, tone, label) => {
      const v = badgeSet.children.find(c => c.name === "tone=" + (tone || "neutral")) || badgeSet.defaultVariant;
      const inst = v.createInstance();
      inst.setProperties({ [badgeKey]: label });
      p.appendChild(inst);
      return inst;
    };
    const mkBtn = (p, variant, label) => {
      const v = btnSet.children.find(c => c.name === "variant=" + (variant || "secondary")) || btnSet.defaultVariant;
      const inst = v.createInstance();
      inst.setProperties({ [btnKey]: label });
      p.appendChild(inst);
      return inst;
    };
    const mkStage = (p, st) => {
      const v = stageSet.children.find(c => c.name === "state=" + st.state) || stageSet.defaultVariant;
      const inst = v.createInstance();
      inst.setProperties({ [stTitleKey]: st.title, [stRiskKey]: st.risk, [stStatKey]: st.status });
      p.appendChild(inst);
      return inst;
    };
    const mkCard = (p, name, w, bgK, stK) => {
      const f = autoFrame(p, "VERTICAL", name, 8, 14, 14);
      f.resize(w, 60);
      f.layoutSizingHorizontal = "FIXED";
      f.layoutSizingVertical = "HUG";
      f.cornerRadius = 10;
      f.fills = bound(bgK || "color/bg/paper");
      if (stK) { f.strokes = bound(stK); f.strokeWeight = 1; }
      return f;
    };

    const frameMap = new Map();
    const pendingReactions = [];
    let pagesCreated = [page1];
    let canMultiPage = true;
    for (let pi = 1; pi < SPEC.pages.length; pi++) {
      try {
        const np = figma.createPage();
        np.name = SPEC.pages[pi].name;
        pagesCreated.push(np);
      } catch {
        canMultiPage = false;
        break;
      }
    }
    if (canMultiPage) page1.name = SPEC.pages[0].name;

    for (const [pIdx, pSpec] of SPEC.pages.entries()) {
      const targetPage = canMultiPage ? pagesCreated[pIdx] : page1;
      if (canMultiPage && targetPage !== figma.currentPage) await figma.setCurrentPageAsync(targetPage);
      const baseY = canMultiPage ? (pIdx === 0 ? 240 : 0) : (240 + pIdx * 1120);

      for (const [sIdx, sc] of pSpec.screens.entries()) {
        const xPos = (sIdx % 3) * 1560;
        const yPos = baseY + Math.floor(sIdx / 3) * 1060;

        if (sc.mobileShowcase) {
          const root = autoFrame(null, "VERTICAL", prefix + sc.name, 18, 24, 24);
          root.x = xPos; root.y = yPos;
          root.resize(1298, 940);
          root.layoutSizingHorizontal = "FIXED";
          root.layoutSizingVertical = "FIXED";
          root.fills = bound("color/bg/canvas");
          root.strokes = bound("color/border/subtle");
          root.strokeWeight = 1;
          root.cornerRadius = 14;
          targetPage.appendChild(root);
          frameMap.set(sc.id, root);

          const hdr = autoFrame(root, "HORIZONTAL", "Header", 12, 0, 0);
          hdr.layoutSizingHorizontal = "FILL";
          hdr.primaryAxisAlignItems = "SPACE_BETWEEN";
          addText(hdr, "Title", sc.heading, 19, "color/text/ink", true);
          for (const l of sc.links) pendingReactions.push([mkBtn(hdr, l.variant, l.label), l.to]);

          const row = autoFrame(root, "HORIZONTAL", "Phones", 32, 0, 0);
          for (const ph of sc.phones) {
            const pFrame = autoFrame(row, "VERTICAL", ph.title, 10, 16, 18);
            pFrame.resize(390, 820);
            pFrame.layoutSizingHorizontal = "FIXED";
            pFrame.layoutSizingVertical = "FIXED";
            pFrame.fills = bound("color/bg/paper");
            pFrame.strokes = bound("color/text/ink");
            pFrame.strokeWeight = 5;
            pFrame.cornerRadius = 14;
            const sh = autoFrame(pFrame, "HORIZONTAL", "StatusBar", 8, 0, 0);
            sh.layoutSizingHorizontal = "FILL";
            sh.primaryAxisAlignItems = "SPACE_BETWEEN";
            addText(sh, "Step", ph.step, 12, "color/text/muted", true);
            mkBadge(sh, ph.tone, ph.badge);
            addWrap(pFrame, "Title", ph.title, 15, "color/text/ink", true, 358);
            for (const b of ph.blocks) {
              const bc = mkCard(pFrame, b.title, 358, toneMap[b.tone][0], b.tone === "neutral" ? "color/border/subtle" : toneMap[b.tone][1]);
              addWrap(bc, "BT", b.title, 13, "color/text/ink", true, 330);
              addWrap(bc, "BB", b.body, 12, "color/text/secondary", false, 330);
            }
            for (const [bi, bt] of (ph.footerBtns || []).entries()) {
              const bInst = mkBtn(pFrame, bi === 0 ? "disabled" : "secondary", bt);
              bInst.layoutSizingHorizontal = "FILL";
            }
          }
          continue;
        }

        if (sc.matrix) {
          const root = autoFrame(null, "VERTICAL", prefix + sc.name, 14, 24, 24);
          root.x = xPos; root.y = yPos;
          root.resize(1440, 620);
          root.layoutSizingHorizontal = "FIXED";
          root.layoutSizingVertical = "HUG";
          root.fills = bound("color/bg/paper");
          root.strokes = bound("color/border/subtle");
          root.strokeWeight = 1;
          root.cornerRadius = 14;
          targetPage.appendChild(root);
          frameMap.set(sc.id, root);

          const hdr = autoFrame(root, "HORIZONTAL", "Header", 12, 0, 0);
          hdr.layoutSizingHorizontal = "FILL";
          hdr.primaryAxisAlignItems = "SPACE_BETWEEN";
          addText(hdr, "Title", sc.heading, 20, "color/text/ink", true);
          for (const l of sc.links) pendingReactions.push([mkBtn(hdr, l.variant, l.label), l.to]);

          for (const r of sc.rows) {
            const row = autoFrame(root, "HORIZONTAL", r.level, 14, 14, 12);
            row.layoutSizingHorizontal = "FILL";
            row.fills = bound("color/bg/canvas");
            row.strokes = bound("color/border/subtle");
            row.strokeWeight = 1;
            row.cornerRadius = 10;
            mkBadge(row, r.tone, r.level);
            mkBadge(row, "blue", r.al);
            addWrap(row, "Trigger", r.trigger, 13, "color/text/ink", true, 360);
            addWrap(row, "UI", r.ui, 13, "color/text/secondary", false, 640);
          }
          continue;
        }

        // Standard 3-column / 2-column 办公 Agent Workbench
        const root = autoFrame(null, "HORIZONTAL", prefix + sc.name, 0, 0, 0);
        root.x = xPos; root.y = yPos;
        root.resize(1440, 940);
        root.layoutSizingHorizontal = "FIXED";
        root.layoutSizingVertical = "FIXED";
        root.fills = bound("color/bg/paper");
        root.strokes = bound("color/border/subtle");
        root.strokeWeight = 1;
        root.cornerRadius = 14;
        targetPage.appendChild(root);
        frameMap.set(sc.id, root);

        const rail = autoFrame(root, "VERTICAL", "LeftRail", 12, 12, 18);
        rail.resize(226, 940);
        rail.layoutSizingHorizontal = "FIXED";
        rail.layoutSizingVertical = "FILL";
        rail.fills = bound("color/bg/rail");
        rail.strokes = bound("color/border/subtle");
        rail.strokeWeight = 1;

        const brand = autoFrame(rail, "HORIZONTAL", "Brand", 8, 4, 2);
        const svg = figma.createNodeFromSvg('<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><rect x="2" y="2" width="20" height="20" rx="5" fill="#2460ED"/><path d="M8 12.5l2.8 2.8L16.5 9" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>');
        svg.resize(24, 24);
        brand.appendChild(svg);
        addText(brand, "BrandName", SPEC.brand, 17, "color/text/ink", true);

        const newBtn = mkBtn(rail, "primary", "+ 新建任务");
        newBtn.layoutSizingHorizontal = "FILL";
        if (sc.id !== "fig4_entry") pendingReactions.push([newBtn, "fig4_entry"]);

        addText(rail, "NavHeading", "工作区", 11, "color/text/muted", true);
        const navTargets = ["fig4_entry", "fig10_minutes", "fig14_entry"];
        SPEC.workspaces.forEach((ws, wi) => {
          const ni = autoFrame(rail, "HORIZONTAL", ws, 8, 10, 9);
          ni.resize(202, 38);
          ni.layoutSizingHorizontal = "FIXED";
          ni.cornerRadius = 6;
          ni.fills = bound(wi === sc.activeWorkspace ? "color/brand/blue-soft" : "color/bg/rail");
          addText(ni, "Label", ws, 13, wi === sc.activeWorkspace ? "color/brand/blue" : "color/text/secondary", wi === sc.activeWorkspace);
          if (sc.id !== navTargets[wi]) pendingReactions.push([ni, navTargets[wi]]);
        });

        const mat = mkCard(rail, "MaterialsBox", 202, "color/bg/paper", "color/border/subtle");
        addText(mat, "MatTitle", "共享资料库 · " + SPEC.materials.total + " 份只读原件", 11, "color/text/ink", true);
        for (const fLine of SPEC.materials.folders) addWrap(mat, "FileItem", fLine, 11, "color/text/secondary", false, 174);

        if (sc.tasks) {
          const mid = autoFrame(root, "VERTICAL", "TaskListColumn", 10, 12, 18);
          mid.resize(258, 940);
          mid.layoutSizingHorizontal = "FIXED";
          mid.layoutSizingVertical = "FILL";
          mid.fills = bound("color/bg/paper");
          mid.strokes = bound("color/border/subtle");
          mid.strokeWeight = 1;
          addText(mid, "ColTitle", "任务列表", 15, "color/text/ink", true);
          sc.tasks.forEach((tk, ti) => {
            const isSel = ti === sc.selectedTask;
            const tc = mkCard(mid, tk.title, 234, isSel ? "color/brand/blue-soft" : "color/bg/paper", isSel ? "color/brand/blue" : "color/border/subtle");
            addWrap(tc, "Title", tk.title, 13, "color/text/ink", true, 206);
            mkBadge(tc, tk.tone, tk.badge);
            if (ti === 1 && sc.id !== "fig5_stop") pendingReactions.push([tc, "fig5_stop"]);
          });
        }

        const mainW = sc.tasks ? 956 : 1214;
        const innerW = mainW - 56;
        const main = autoFrame(root, "VERTICAL", "MainWorkspace", 0, 0, 0);
        main.resize(mainW, 940);
        main.layoutSizingHorizontal = "FILL";
        main.layoutSizingVertical = "FILL";
        main.fills = bound("color/bg/paper");

        const topbar = autoFrame(main, "HORIZONTAL", "Topbar", 12, 28, 14);
        topbar.layoutSizingHorizontal = "FILL";
        topbar.primaryAxisAlignItems = "SPACE_BETWEEN";
        topbar.strokes = bound("color/border/subtle");
        topbar.strokeWeight = 1;
        addText(topbar, "Breadcrumb", sc.breadcrumb, 13, "color/text/secondary", true);
        mkBadge(topbar, sc.statusTone, sc.statusText);

        const body = autoFrame(main, "VERTICAL", "MainBody", 14, 28, 20);
        body.layoutSizingHorizontal = "FILL";
        body.layoutSizingVertical = "FILL";

        if (sc.demo2Tabs) {
          const tabRow = autoFrame(body, "HORIZONTAL", "Demo2Tabs", 8, 0, 0);
          for (const t of sc.demo2Tabs) {
            const active = t.endsWith("*");
            const lbl = t.replace(/\\*$/, "");
            const btn = mkBtn(tabRow, active ? "subtle" : "secondary", lbl);
            pendingReactions.push([btn, lbl.includes("实战") ? "fig12a_fastpath" : "fig10_minutes"]);
          }
        }

        addWrap(body, "H1", sc.heading, 21, "color/text/ink", true, innerW);
        if (sc.subtitle) addWrap(body, "Sub", sc.subtitle, 13, "color/text/secondary", false, innerW);
        if (sc.prompt) {
          const pb = mkCard(body, "PromptBox", innerW, "color/brand/blue-soft", "color/brand/blue");
          addWrap(pb, "PromptText", sc.prompt, 14, "color/text/ink", false, innerW - 28);
        }
        if (sc.presets) {
          const pr = autoFrame(body, "HORIZONTAL", "PresetGrid", 12, 0, 0);
          for (const p of sc.presets) {
            const pc = mkCard(pr, p.title, 284, "color/bg/canvas", "color/border/subtle");
            mkBadge(pc, p.tone, p.tag);
            addWrap(pc, "Name", p.title, 13, "color/text/ink", true, 256);
            addWrap(pc, "Desc", p.desc, 12, "color/text/secondary", false, 256);
          }
        }
        if (sc.stages) {
          const sr = autoFrame(body, "HORIZONTAL", "StageRow", 12, 0, 0);
          for (const st of sc.stages) {
            const stInst = mkStage(sr, st);
            if (st.to) pendingReactions.push([stInst, st.to]);
          }
        }
        if (sc.lanes) {
          for (const ln of sc.lanes) {
            const lc = mkCard(body, ln.title, innerW, "color/bg/paper", toneMap[ln.tone][1]);
            const lh = autoFrame(lc, "HORIZONTAL", "Head", 10, 0, 0);
            addText(lh, "Title", ln.title, 15, "color/text/ink", true);
            mkBadge(lh, ln.tone, ln.badge);
            addWrap(lc, "Summary", ln.summary, 13, toneMap[ln.tone][1], false, innerW - 28);
            if (!sc.folded) {
              const sr = autoFrame(lc, "HORIZONTAL", "Steps", 12, 0, 0);
              for (const st of ln.steps) mkStage(sr, st);
            }
            pendingReactions.push([mkBtn(lc, "secondary", ln.cta), ln.to]);
          }
        }
        if (sc.columns) {
          const colRow = autoFrame(body, "HORIZONTAL", "Columns", 12, 0, 0);
          const colW = Math.floor((innerW - (sc.columns.length - 1) * 12) / sc.columns.length);
          for (const col of sc.columns) {
            const cc = mkCard(colRow, col.title, colW, toneMap[col.tone][0], col.tone === "neutral" ? "color/border/subtle" : toneMap[col.tone][1]);
            addWrap(cc, "T", col.title, 13, "color/text/ink", true, colW - 28);
            addWrap(cc, "B", col.body, 12, "color/text/secondary", false, colW - 28);
          }
        }
        if (sc.cases) {
          for (const cs of sc.cases) {
            const cc = mkCard(body, cs.title, innerW, cs.to ? "color/semantic/amber-soft" : "color/bg/paper", cs.to ? "color/semantic/amber" : "color/border/subtle");
            const ch = autoFrame(cc, "HORIZONTAL", "Head", 10, 0, 0);
            mkBadge(ch, cs.tone, cs.badge);
            addText(ch, "Title", cs.title, 14, "color/text/ink", true);
            addWrap(cc, "Why", "为什么是这一档：" + cs.why, 12, "color/text/secondary", false, innerW - 28);
            if (cs.to) pendingReactions.push([cc, cs.to]);
          }
        }
        if (sc.factors) {
          const ft = mkCard(body, "FiveFactorTable", innerW, "color/bg/paper", "color/border/subtle");
          for (const f of sc.factors) {
            const fr = autoFrame(ft, "HORIZONTAL", f.factor, 10, 12, 8);
            fr.resize(innerW - 28, 36);
            fr.layoutSizingHorizontal = "FIXED";
            fr.fills = bound(f.driver ? "color/semantic/amber-soft" : "color/bg/canvas");
            fr.cornerRadius = 6;
            addWrap(fr, "Factor", f.factor, 13, "color/text/ink", true, 96);
            addWrap(fr, "Val", f.val, 13, f.driver ? "color/semantic/amber" : "color/text/ink", f.driver, 250);
            addWrap(fr, "Basis", f.basis, 12, "color/text/secondary", false, innerW - 490);
            mkBadge(fr, f.driver ? "amber" : "neutral", "下限 " + f.floor);
          }
        }
        if (sc.formula) {
          const fb = mkCard(body, "FormulaBar", innerW, "color/brand/blue-soft", "color/brand/blue");
          addWrap(fb, "Formula", sc.formula, 13, "color/brand/blue", true, innerW - 28);
        }
        if (sc.checks) {
          const ckc = mkCard(body, "StrongChecksCard", innerW, "color/bg/paper", "color/semantic/amber");
          for (const ck of sc.checks) addWrap(ckc, "Check", ck, 13, "color/text/ink", false, innerW - 28);
        }
        for (const cd of sc.cards || []) {
          const card = mkCard(body, cd.title, innerW, toneMap[cd.tone][0], cd.tone === "neutral" ? "color/border/subtle" : toneMap[cd.tone][1]);
          mkBadge(card, cd.tone, cd.badge);
          addWrap(card, "Title", cd.title, 14, "color/text/ink", true, innerW - 28);
          addWrap(card, "Body", cd.body, 13, "color/text/secondary", false, innerW - 28);
        }
        if (sc.evidence) {
          const er = autoFrame(body, "HORIZONTAL", "EvidencePair", 16, 0, 0);
          const ew = Math.floor((innerW - 16) / 2);
          for (const ev of sc.evidence) {
            const ec = mkCard(er, ev.source, ew, "color/bg/paper", "color/border/subtle");
            const eh = autoFrame(ec, "HORIZONTAL", "Head", 8, 0, 0);
            addText(eh, "Src", ev.source, 13, "color/text/ink", true);
            addText(eh, "Loc", ev.locator, 11, "color/brand/blue", true);
            const qb = mkCard(ec, "Quote", ew - 28, "color/brand/blue-soft", null);
            addWrap(qb, "Excerpt", ev.excerpt, 13, "color/text/ink", false, ew - 56);
          }
        }
        if (sc.links) {
          const actRow = autoFrame(body, "HORIZONTAL", "Actions", 12, 0, 0);
          for (const l of sc.links) pendingReactions.push([mkBtn(actRow, l.variant, l.label), l.to]);
        }

        const foot = autoFrame(main, "HORIZONTAL", "DeliveryFooter", 8, 28, 10);
        foot.layoutSizingHorizontal = "FILL";
        foot.fills = bound("color/bg/rail");
        foot.strokes = bound("color/border/subtle");
        foot.strokeWeight = 1;
        addText(foot, "FootNote", "只读沙箱边界：所有外部写操作需人确认 · 模型锁定 deepseek-v4.1-flash", 12, "color/text/muted", false);
      }

      if (canMultiPage) {
        const starts = pSpec.flowStarts || [pSpec.flowStart];
        targetPage.flowStartingPoints = starts.map(st => ({ nodeId: frameMap.get(st).id, name: frameMap.get(st).name }));
      }
    }

    for (const [btn, destId] of pendingReactions) {
      const dest = frameMap.get(destId);
      if (dest) {
        await btn.setReactionsAsync([{ trigger: { type: "ON_CLICK" }, actions: [{ type: "NODE", destinationId: dest.id, navigation: "NAVIGATE", transition: null }] }]);
      }
    }
    if (!canMultiPage) {
      page1.flowStartingPoints = SPEC.pages.map(p => ({ nodeId: frameMap.get(p.flowStart).id, name: p.flowName }));
    }
    figma.closePlugin("已生成高保真三场景原型：" + frameMap.size + " 个画板，可在右上角 Present 直接播放。");
  } catch (err) {
    for (const n of created.reverse()) if (!n.removed) n.remove();
    figma.closePlugin("生成中止（已回滚）：" + String(err));
  }
})();
`;
}

function runVerify(codeJs, allScreens) {
  let idSeq = 0;
  const msgs = [];
  class MockNode {
    constructor(type) {
      this.type = type;
      this.id = "mock:" + (++idSeq);
      this.children = [];
      this.name = "";
      this.x = 0; this.y = 0; this.width = 100; this.height = 40;
      this.removed = false;
      this.componentProperties = {};
    }
    appendChild(c) { if (c.parent) c.parent.children = c.parent.children.filter(x => x !== c); c.parent = this; this.children.push(c); }
    resize(w, h) { this.width = w; this.height = h; }
    resizeWithoutConstraints(w, h) { this.width = w; this.height = h; }
    findOne(fn) {
      for (const c of this.children) {
        if (fn(c)) return c;
        const deep = c.findOne(fn);
        if (deep) return deep;
      }
      return null;
    }
    addComponentProperty(name, type, val) { return `${name}#${++idSeq}:0`; }
    createInstance() {
      const inst = new MockNode("INSTANCE");
      for (const c of this.children) {
        const cp = new MockNode(c.type);
        cp.name = c.name; cp.characters = c.characters;
        inst.appendChild(cp);
      }
      return inst;
    }
    setProperties(p) { this.componentProperties = { ...this.componentProperties, ...p }; }
    async setReactionsAsync(r) { this.reactions = r; }
    remove() { if (this.parent) this.parent.children = this.parent.children.filter(x => x !== this); this.removed = true; }
  }
  const page1 = new MockNode("PAGE");
  const pages = [page1];
  const figma = {
    currentPage: page1,
    root: { children: pages },
    createPage() { const p = new MockNode("PAGE"); pages.push(p); return p; },
    async setCurrentPageAsync(p) { this.currentPage = p; },
    createFrame: () => new MockNode("FRAME"),
    createText: () => new MockNode("TEXT"),
    createComponent: () => new MockNode("COMPONENT"),
    createNodeFromSvg: () => new MockNode("FRAME"),
    combineAsVariants(arr, parent) {
      const cs = new MockNode("COMPONENT_SET");
      for (const a of arr) cs.appendChild(a);
      parent.appendChild(cs);
      return cs;
    },
    variables: {
      createVariableCollection() { return { modes: [{ modeId: "m1" }], renameMode() {} }; },
      createVariable() { return { setValueForMode() {}, scopes: [] }; },
      setBoundVariableForPaint(p) { return p; },
    },
    listAvailableFontsAsync: async () => [
      { fontName: { family: "Noto Sans SC", style: "Regular" } },
      { fontName: { family: "Noto Sans SC", style: "Bold" } },
    ],
    loadFontAsync: async () => {},
    closePlugin: msg => msgs.push(msg),
  };
  return (async () => {
    await vm.runInNewContext(codeJs, { figma });
    assert.equal(pages.length, 3, "Expected 3 pages created");
    assert.match(msgs[0], /15 个画板/, "Expected 15 screens message, got: " + msgs[0]);
    const totalFrames = pages.flatMap(p => p.children.filter(n => n.type === "FRAME" && !n.name.includes("Master Components"))).length;
    assert.equal(totalFrames, allScreens.size, "Frame count mismatch");
    // Re-run idempotency check on page1
    await figma.setCurrentPageAsync(page1);
    await vm.runInNewContext(codeJs, { figma });
    assert.match(msgs[1], /未重复覆盖/, "Expected idempotency guard on re-run");
    console.log(`VERIFIED: ${pages.length} pages, ${totalFrames} high-fidelity screens, idempotency OK, review.html + code.js up to date.`);
  })();
}

const allScreens = validateSpec(spec);
const htmlOut = generateReviewHtml(spec);
const codeOut = generateFigmaPluginCode(spec);
fs.writeFileSync(path.join(DIR, "review.html"), htmlOut, "utf8");
fs.writeFileSync(path.join(DIR, "code.js"), codeOut, "utf8");

if (process.argv.includes("--export-plugin")) {
  const idx = process.argv.indexOf("--export-plugin");
  const manifestPath = process.argv[idx + 1];
  const outDir = process.argv[idx + 2];
  if (!manifestPath || !outDir) throw Error("Usage: node build_local_figma.cjs --export-plugin <issued-manifest.json> <new-output-dir>");
  const id = JSON.parse(fs.readFileSync(manifestPath, "utf8")).id;
  if (typeof id !== "string" || !/^\d+$/.test(id)) throw Error("Valid numeric Figma-issued plugin ID required in manifest.json");
  fs.mkdirSync(outDir, { recursive: false });
  fs.copyFileSync(path.join(DIR, "code.js"), path.join(outDir, "code.js"), fs.constants.COPYFILE_EXCL);
  fs.writeFileSync(path.join(outDir, "manifest.json"), JSON.stringify({
    name: "办公 Agent 高保真原型生成器 v2.1",
    id,
    api: "1.0.0",
    main: "code.js",
    editorType: ["figma"],
    documentAccess: "dynamic-page",
    networkAccess: { allowedDomains: ["none"] },
  }, null, 2), { flag: "wx" });
  console.log("Exported Figma local plugin to:", outDir);
}

if (process.argv.includes("--verify")) {
  runVerify(codeOut, allScreens).catch(err => {
    console.error(err);
    process.exitCode = 1;
  });
} else {
  console.log(`Built review.html & code.js (${allScreens.size} screens across ${spec.pages.length} pages).`);
}
