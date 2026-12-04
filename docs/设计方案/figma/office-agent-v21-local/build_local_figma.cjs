#!/usr/bin/env node
/**
 * Builds the local high-fidelity Office Agent Figma Desktop Plugin (`code.js`)
 * and offline 3-column interactive HTML prototype (`review.html`) from `spec.json`.
 *
 * v4.0 Flagship Design System (Apple HIG x Linear x Lenovo AI Workstation):
 *   - Porcelain canvas (#F4F6FB), elevated white cards with layered soft drop shadows
 *   - Sapphire-to-Indigo primary gradients (#2563EB -> #4338CA) & refined SVG iconography
 *   - Demo 2 C-MAV v2.1 3-Agent Escalation Arena with SVG dual-branch Bezier merge & mini diff previews
 *   - Demo 3 Risk Lens with L0-L5 spectrum bar, 5-dot severity meters & iPhone 16 Pro Dynamic Island bezels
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
<title>${escapeHtml(s.title)} · 旗舰高保真交互原型 v4.0</title>
<style>
  :root {
    --ink: #0f172a;
    --ink-soft: #475569;
    --muted: #64748b;
    --line: #e2e8f0;
    --line-soft: #edf2f7;
    --paper: #ffffff;
    --canvas: #f4f6fb;
    --rail: #f8fafd;
    --blue: #2563eb;
    --indigo: #4338ca;
    --blue-soft: #eef4ff;
    --blue-line: #bfdbfe;
    --violet: #7c3aed;
    --violet-soft: #f5f3ff;
    --cyan: #0891b2;
    --cyan-soft: #ecfeff;
    --green: #059669;
    --green-soft: #ecfdf5;
    --green-line: #a7f3d0;
    --amber: #d97706;
    --amber-dark: #92400e;
    --amber-soft: #fffbeb;
    --amber-line: #fde68a;
    --red: #e11d48;
    --red-soft: #fff1f2;
    --red-line: #fecdd3;
    --shadow-sm: 0 1px 2px rgba(15, 23, 42, .04), 0 2px 6px rgba(15, 23, 42, .03);
    --shadow-md: 0 2px 4px rgba(15, 23, 42, .03), 0 10px 26px -6px rgba(15, 23, 42, .07);
    --shadow-blue: 0 6px 18px -4px rgba(37, 99, 235, .36);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "PingFang SC", "Microsoft YaHei UI", "Noto Sans SC", -apple-system, BlinkMacSystemFont, sans-serif;
    background: #ebeff7;
    color: var(--ink);
    font-size: 14px;
    -webkit-font-smoothing: antialiased;
  }
  .toolbar {
    position: sticky; top: 0; z-index: 30;
    display: flex; flex-wrap: wrap; align-items: center; gap: 7px;
    padding: 10px 18px;
    background: linear-gradient(90deg, #0f172a 0%, #1e293b 100%);
    color: #fff; font-size: 12px;
    box-shadow: 0 4px 16px rgba(15, 23, 42, .18);
  }
  .toolbar strong { font-size: 13px; margin-right: 8px; letter-spacing: .2px; }
  .toolbar a {
    color: #cbd5e1; text-decoration: none; padding: 4px 9px; border-radius: 6px;
    background: rgba(255,255,255,.07); transition: all .15s;
  }
  .toolbar a:hover { background: rgba(255,255,255,.15); color: #fff; }
  .toolbar a.is-active { background: linear-gradient(135deg, var(--blue), var(--indigo)); color: #fff; font-weight: 600; }

  .stage-wrap { padding: 18px; display: flex; justify-content: center; }
  .wb {
    width: 1440px; max-width: 100%; min-height: 880px;
    background: #ffffff;
    border: 1px solid #dce2eb;
    border-radius: 10px;
    display: grid; grid-template-columns: 224px 248px minmax(0, 1fr);
    overflow: hidden;
    box-shadow: 0 12px 32px -12px rgba(15, 23, 42, .12);
  }
  .wb.no-mid { grid-template-columns: 224px minmax(0, 1fr); }

  /* Left Rail (aligned with unified-workbench.css) */
  .rail {
    background: #f7f8fa;
    border-right: 1px solid #e5e8ee;
    padding: 18px 14px 14px;
    display: flex; flex-direction: column; gap: 11px;
  }
  .brand { display: flex; align-items: center; gap: 10px; padding: 2px 4px 6px; }
  .brand-icon {
    width: 34px; height: 34px; border-radius: 8px; flex: none;
    background: #2460ed;
    display: flex; align-items: center; justify-content: center;
  }
  .brand-text b { display: block; font-size: 16px; font-weight: 700; color: #18202e; line-height: 1.2; }
  .brand-text span { display: block; font-size: 11px; color: #7b8495; font-weight: 500; margin-top: 2px; }
  .new-btn {
    background: #2460ed;
    color: #fff; border: 0; border-radius: 6px; padding: 10px 14px;
    font-weight: 600; font-size: 13.5px; text-align: center; text-decoration: none;
    display: flex; align-items: center; justify-content: center; gap: 6px;
  }
  .nav-lbl { font-size: 11px; color: #7b8495; font-weight: 600; margin-top: 4px; padding: 0 6px; }
  .nav-list { display: flex; flex-direction: column; gap: 4px; }
  .nav-item {
    position: relative; display: flex; align-items: center; gap: 9px;
    padding: 9px 11px; border-radius: 6px; color: #465267;
    text-decoration: none; font-size: 13px; font-weight: 500;
  }
  .nav-item svg { flex: none; opacity: .76; }
  .nav-item.is-active {
    background: #e7efff;
    color: #215de5; font-weight: 600;
  }
  .nav-item.is-active svg { opacity: 1; color: #215de5; }

  .demo-switch {
    border: 1px solid #e5e8ee; border-radius: 6px; padding: 9px 11px;
    background: #ffffff;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }
  .demo-switch b { display: block; color: #18202e; font-size: 12.5px; }
  .demo-switch span { display: block; color: #7b8495; font-size: 11px; margin-top: 2px; }
  .demo-switch .sw {
    width: 32px; height: 18px; border-radius: 99px; background: #cbd5e1;
    position: relative; flex: none;
  }
  .demo-switch .sw::after {
    content: ""; position: absolute; width: 14px; height: 14px; border-radius: 50%;
    background: #fff; top: 2px; left: 2px; box-shadow: 0 1px 2px rgba(0,0,0,.18);
  }

  .mat-box {
    margin-top: auto; background: #ffffff; border: 1px solid #e5e8ee;
    border-radius: 6px; padding: 11px;
    display: flex; flex-direction: column; gap: 7px;
  }
  .mat-head { display: flex; align-items: center; justify-content: space-between; font-size: 12px; font-weight: 600; color: #18202e; }
  .mat-chips { display: flex; flex-wrap: wrap; gap: 4px; }
  .fchip { font-size: 10px; font-weight: 600; padding: 2px 6px; border-radius: 4px; }
  .fchip.xlsx { background: #eaf7f0; color: #168465; }
  .fchip.docx { background: #edf3ff; color: #2460ed; }
  .fchip.pdf  { background: #fff0ed; color: #c14141; }
  .fchip.pptx { background: #fff4e2; color: #b77717; }
  .mat-list { display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: #465267; }
  .mat-row { display: flex; align-items: center; gap: 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .mat-dot { width: 6px; height: 6px; border-radius: 50%; flex: none; }

  .sandbox-pill {
    display: flex; align-items: center; gap: 6px; padding: 7px 9px;
    border-radius: 6px; background: #ffffff; border: 1px solid #e5e8ee;
    font-size: 10.5px; font-weight: 500; color: #516783;
    white-space: nowrap;
  }
  .live-dot {
    width: 7px; height: 7px; border-radius: 50%; background: #168465; flex: none;
  }

  /* Middle Task Column (aligned with .unified-tasks) */
  .mid {
    border-right: 1px solid #e5e8ee; padding: 18px 0 12px;
    display: flex; flex-direction: column; gap: 0; background: #ffffff;
  }
  .mid-head { display: flex; align-items: center; justify-content: space-between; padding: 0 18px 10px; }
  .mid h3 { margin: 0; font-size: 16px; font-weight: 700; color: #18202e; }
  .mid-cnt { font-size: 11px; font-weight: 600; color: #7b8495; background: #f4f6f8; padding: 2px 7px; border-radius: 4px; }
  .mid-search {
    margin: 0 14px 12px; padding: 7px 10px; border-radius: 5px;
    background: #f7f8fa; border: 1px solid #edf0f5; font-size: 12px; color: #8c95a4;
  }
  .task-card {
    border: 0; border-bottom: 1px solid #f1f3f6; border-left: 3px solid transparent;
    padding: 13px 16px;
    display: flex; flex-direction: column; gap: 6px; text-decoration: none;
    color: inherit; background: #ffffff;
  }
  .task-card.is-sel {
    border-left-color: #2460ed; background: #edf3ff;
  }
  .task-top { display: flex; align-items: flex-start; gap: 7px; }
  .tdot { width: 7px; height: 7px; border-radius: 50%; margin-top: 5px; flex: none; }
  .tdot.blue { background: #2460ed; }
  .tdot.amber { background: #b77717; }
  .tdot.green { background: #168465; }
  .tdot.red { background: #c14141; }
  .tdot.neutral { background: #94a3b8; }
  .task-card strong { font-size: 13px; font-weight: 600; line-height: 1.4; color: #18202e; }
  .mid-foot { margin-top: auto; padding: 12px 18px 4px; font-size: 11px; color: #98a0ad; }

  /* Main Area (aligned with .unified-main) */
  .main { display: flex; flex-direction: column; min-width: 0; background: #ffffff; }
  .topbar {
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 13px 26px; background: #ffffff;
    border-bottom: 1px solid #e7eaf0; font-size: 13px; color: #697589;
  }
  .bc { display: flex; align-items: center; gap: 7px; font-weight: 500; }
  .body { padding: 20px 26px 18px; display: flex; flex-direction: column; gap: 13px; flex: 1; }
  .body h1 { margin: 0; font-size: 21px; font-weight: 700; line-height: 1.35; color: #18202e; }
  .sub { margin: 0; color: #697589; font-size: 13px; line-height: 1.55; }
  .ws-tabs { display: flex; gap: 22px; border-bottom: 1px solid #e5e8ee; margin-top: 2px; }
  .ws-tab { padding: 8px 4px; font-size: 13.5px; color: #697589; border-bottom: 2.5px solid transparent; font-weight: 500; }
  .ws-tab.is-on { color: #2460ed; border-bottom-color: #2460ed; font-weight: 600; }

  /* Pills & Badges */
  .pill {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 3px 10px; border-radius: 99px; font-size: 11px; font-weight: 700; width: fit-content;
  }
  .tone-blue { background: var(--blue-soft); color: var(--blue); border: 1px solid var(--blue-line); }
  .tone-green { background: var(--green-soft); color: #047857; border: 1px solid var(--green-line); }
  .tone-amber { background: var(--amber-soft); color: var(--amber-dark); border: 1px solid var(--amber-line); }
  .tone-red { background: var(--red-soft); color: #be123c; border: 1px solid var(--red-line); }
  .tone-violet { background: var(--violet-soft); color: var(--violet); border: 1px solid #ddd6fe; }
  .tone-neutral { background: #f1f5f9; color: var(--ink-soft); border: 1px solid var(--line); }

  /* Cards (unified flat crisp style matching real demo UI) */
  .card {
    border: 1px solid #e5e8ee; border-radius: 8px; padding: 13px 16px;
    display: flex; flex-direction: column; gap: 7px; background: #ffffff;
  }
  .card.bg-amber { background: #fffaf0; border-color: #f0c98d; }
  .card.bg-green { background: #f3fbf7; border-color: #9ed8be; }
  .card.bg-red   { background: #fff5f5; border-color: #f5c6be; }
  .card.bg-blue  { background: #f5f8ff; border-color: #bdd4fb; }
  .card.bg-neutral { background: #ffffff; }
  .card-title { font-size: 14px; font-weight: 600; color: #18202e; }
  .card-body { font-size: 13px; color: #465267; line-height: 1.6; white-space: pre-line; }

  /* Demo 1 Entry Header (left-aligned matching real unified-workbench) */
  .hero-center { text-align: left; padding: 2px 0; }
  .hero-center h1 { font-size: 22px; font-weight: 700; color: #18202e; }
  .hero-center .sub { max-width: none; margin: 4px 0 0; }
  .composer {
    background: #ffffff; border: 1px solid #dce2eb; border-radius: 8px;
    padding: 15px 16px;
    display: flex; flex-direction: column; gap: 12px;
  }
  .cases-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  .case-tile {
    border: 1px solid #e5e8ee; border-radius: 6px; padding: 11px 12px;
    background: #f7f8fa; text-decoration: none; color: inherit;
    display: flex; flex-direction: column; gap: 6px;
  }
  .case-tile.is-hl { border-color: #d97706; background: #fffaf0; }
  .case-tile strong { font-size: 13px; font-weight: 600; color: #18202e; line-height: 1.4; }
  .case-tile small { font-size: 11.5px; color: #516783; line-height: 1.45; }
  .composer-text { font-size: 14px; color: var(--ink); line-height: 1.7; }
  .composer-foot { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px; padding-top: 10px; border-top: 1px solid var(--line-soft); }
  .attach-row { display: flex; flex-wrap: wrap; gap: 8px; }
  .attach-chip {
    display: inline-flex; align-items: center; gap: 6px; padding: 5px 10px;
    border-radius: 8px; font-size: 12px; font-weight: 600;
  }
  .attach-chip.green { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
  .attach-chip.blue  { background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; }

  /* Preset Icon Cards */
  .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
  .preset-card {
    background: var(--paper); border: 1px solid var(--line); border-radius: 14px;
    padding: 16px; box-shadow: var(--shadow-md);
    display: flex; flex-direction: column; gap: 9px;
  }
  .preset-top { display: flex; align-items: center; justify-content: space-between; }
  .medallion {
    width: 38px; height: 38px; border-radius: 11px;
    display: flex; align-items: center; justify-content: center;
  }
  .medallion.amber { background: #fef3c7; color: #b45309; }
  .medallion.red   { background: #ffe4e6; color: #be123c; }
  .medallion.green { background: #d1fae5; color: #047857; }
  .trust-strip {
    margin-top: auto; display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px;
    background: rgba(255,255,255,.78); border: 1px solid var(--line); border-radius: 12px;
    padding: 11px 16px;
  }
  .trust-item {
    display: flex; align-items: center; justify-content: center; gap: 7px;
    font-size: 12px; font-weight: 600; color: var(--ink-soft);
  }
  .trust-item:not(:last-child) { border-right: 1px solid var(--line); }

  /* Workflow Stages */
  .stage-row { display: flex; flex-wrap: wrap; gap: 12px; }
  .stage {
    width: 235px; border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px;
    text-decoration: none; color: inherit; background: var(--paper); box-shadow: var(--shadow-sm);
    display: flex; flex-direction: column; gap: 5px;
  }
  .stage.st-done    { background: #f3fdf8; border-color: #6ee7b7; border-left: 3.5px solid #059669; }
  .stage.st-waiting { background: #fffcf0; border-color: #fcd34d; border-left: 3.5px solid #d97706; }
  .stage.st-blocked { background: #fff5f6; border-color: #fda4af; border-left: 3.5px solid #e11d48; }
  .stage.st-pending { background: #f8fafc; border-left: 3.5px solid #94a3b8; }

  .ev-quote {
    background: linear-gradient(180deg, #f4f8ff 0%, #ebf2ff 100%);
    border-left: 3px solid var(--blue); padding: 11px 13px;
    border-radius: 8px; font-size: 13px; line-height: 1.65; color: var(--ink);
  }

  /* Segmented Tabs */
  .tabs {
    display: inline-flex; gap: 4px; padding: 4px; border-radius: 10px;
    background: #e6ecf5; width: fit-content;
  }
  .tab {
    padding: 6px 14px; border-radius: 7px; font-size: 12.5px; font-weight: 600;
    color: var(--ink-soft); text-decoration: none;
  }
  .tab.is-on { background: var(--paper); color: var(--ink); font-weight: 700; box-shadow: var(--shadow-sm); }

  /* Buttons */
  .actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 2px; }
  .btn {
    display: inline-flex; align-items: center; gap: 6px; padding: 9px 16px;
    border-radius: 9px; font-size: 13px; font-weight: 600; text-decoration: none;
    border: 1px solid transparent;
  }
  .btn-primary {
    background: #2460ed;
    color: #fff;
  }
  .btn-secondary { background: #ffffff; color: #18202e; border-color: #dce2eb; }
  .btn-subtle { background: #edf3ff; color: #2460ed; border-color: #c7d9fc; }
  .btn-disabled { background: #f1f4f8; color: #94a3b8; border-color: #e5e8ee; }

  /* Demo 2 OfficeVal 7-Task Grid */
  .ov-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 11px; }
  .ov-card {
    border: 1px solid var(--line); border-radius: 13px; padding: 13px;
    background: var(--paper); text-decoration: none; color: inherit;
    display: flex; flex-direction: column; gap: 6px; box-shadow: var(--shadow-sm);
  }
  .ov-card.is-sel {
    border: 2px solid var(--blue);
    background: linear-gradient(180deg, #f3f7ff 0%, #eaf1ff 100%);
    box-shadow: 0 8px 20px -8px rgba(37, 99, 235, .28);
  }
  .ov-card .ov-top { display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: var(--muted); font-weight: 700; }
  .ov-card strong { font-size: 13px; color: var(--ink); line-height: 1.38; }
  .ov-card small { font-size: 11.5px; color: var(--ink-soft); line-height: 1.45; }

  /* Demo 2 C-MAV v2.1 Flagship 3-Agent Showpiece */
  .cmav-box {
    border: 1px solid #dce4f2; border-radius: 16px; padding: 16px 18px;
    background: var(--paper); box-shadow: var(--shadow-md);
    display: flex; flex-direction: column; gap: 11px;
  }
  .cmav-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .cmav-head-l { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .cmav-row { display: grid; grid-template-columns: 1fr 28px 1fr 28px 1fr; align-items: stretch; gap: 4px; }
  .cmav-arr { display: flex; align-items: center; justify-content: center; }
  .cmav-node {
    border: 1px solid var(--line); border-radius: 12px; padding: 11px 13px;
    background: #fcfdff; box-shadow: var(--shadow-sm);
    display: flex; flex-direction: column; gap: 5px;
    border-left: 4px solid var(--indigo);
  }
  .cmav-node.n-blue { border-left-color: var(--blue); }
  .cmav-node.n-gate { border-left-color: var(--amber); background: #fffdf8; }
  .cmav-node .ntop { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
  .cmav-node .ntitle { font-size: 13.5px; font-weight: 800; color: var(--ink); }
  .cmav-node .ndesc { font-size: 11.5px; color: var(--ink-soft); line-height: 1.45; }
  .cmav-checks { display: flex; flex-wrap: wrap; gap: 5px; margin-top: auto; }
  .cmav-checks span {
    font-size: 10.5px; font-weight: 700; padding: 2px 7px; border-radius: 6px;
    background: #ecfdf5; border: 1px solid #a7f3d0; color: #047857;
  }
  .cmav-branch-pills { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .cmav-bp {
    font-size: 12px; font-weight: 700; padding: 6px 14px; border-radius: 99px;
    text-align: center; border: 1px solid var(--line); color: var(--muted); background: #eef2f7;
  }
  .cmav-bp.on-green {
    background: linear-gradient(90deg, #059669, #10b981); border-color: #059669; color: #fff;
    box-shadow: 0 4px 12px -3px rgba(5, 150, 105, .42);
  }
  .cmav-bp.on-indigo {
    background: linear-gradient(90deg, #1e293b 0%, #312e81 100%); border-color: #312e81; color: #fff;
    box-shadow: 0 4px 14px -3px rgba(49, 46, 129, .45);
  }
  .cmav-path-a {
    border: 1.5px solid #10b981; background: linear-gradient(90deg, #ecfdf5 0%, #f0fdfa 100%);
    border-radius: 12px; padding: 10px 14px; display: flex; flex-direction: column; gap: 4px;
  }
  .cmav-path-a.is-dim { border: 1px dashed #cbd5e1; background: #f8fafc; opacity: .62; }

  .cmav-arena {
    border: 1px solid #f0c98d;
    background: #fffaf0;
    border-radius: 8px; padding: 11px 13px;
    display: flex; flex-direction: column; gap: 9px;
  }
  .cmav-arena.is-dim { border: 1px dashed #d6dce8; background: #f7f8fa; opacity: .55; }
  .cmav-arena-head { display: flex; justify-content: space-between; align-items: center; }
  .cmav-b-grid { display: grid; grid-template-columns: 1.15fr 40px 1fr 24px 1.2fr; align-items: center; gap: 0; }
  .cmav-stack { display: flex; flex-direction: column; gap: 7px; }

  .ag-card {
    border-radius: 6px; padding: 9px 11px; color: #18202e; background: #ffffff;
    border: 1px solid #dce2eb;
    display: flex; flex-direction: column; gap: 4px;
  }
  .ag-card.ag-blue   { border-color: #93b7ff; background: #f5f9ff; }
  .ag-card.ag-violet { border-color: #168465; background: #f3fbf7; }
  .ag-card.ag-cyan   { border-color: #168465; background: #f3fbf7; min-height: 108px; justify-content: center; }
  .ag-card.ag-amber  { border-color: #168465; background: #f3fbf7; min-height: 108px; }
  .ag-card.is-muted  { background: #ffffff; color: #465267; border: 1px dashed #dce2eb; }
  .ag-top { display: flex; justify-content: space-between; align-items: center; font-size: 10.5px; font-weight: 600; color: #2460ed; }
  .ag-card.ag-amber .ag-top { color: #7e22ce; }
  .ag-card.ag-cyan .ag-top { color: #465267; }
  .ag-chip { padding: 1px 6px; border-radius: 4px; background: #eaf7f0; color: #168465; font-size: 10px; font-weight: 600; }
  .ag-card.is-muted .ag-chip { background: #f1f5f9; color: #7b8495; }
  .ag-card strong { font-size: 12.5px; font-weight: 600; color: #18202e; line-height: 1.3; }
  .ag-card small { font-size: 11px; color: #697589; line-height: 1.35; }
  .diff-pills { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 3px; }
  .diff-pills span { font-size: 10px; font-weight: 600; padding: 2px 6px; border-radius: 4px; background: #edf3ff; color: #2460ed; }
  .ag-card.is-muted .diff-pills span { background: #f1f5f9; color: #7b8495; }
  .mini-slides { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; margin-top: 4px; }
  .mini-slide {
    background: #ffffff; border: 1px solid #e5e8ee; border-radius: 4px; padding: 4px 5px; color: #18202e;
    text-align: center;
  }
  .mini-slide .ms-bar { height: 4px; border-radius: 2px; background: #cbd5e1; margin-bottom: 3px; }
  .mini-slide.ms-b .ms-bar { background: #168465; }
  .mini-slide .ms-line { height: 2.5px; border-radius: 2px; background: #e2e8f0; margin-bottom: 2px; }
  .mini-slide span { display: block; font-size: 9.5px; font-weight: 600; color: #465267; margin-top: 2px; }
  .win-crown {
    margin-top: 4px; align-self: flex-start; display: inline-flex; align-items: center; gap: 4px;
    padding: 2px 8px; border-radius: 4px; background: #eaf7f0; color: #168465;
    font-size: 10.5px; font-weight: 600;
  }

  .cmav-tabs {
    display: flex; flex-wrap: wrap; gap: 5px;
  }
  .cmav-tab { font-size: 11px; font-weight: 500; padding: 4px 9px; border-radius: 4px; background: #f7f8fa; border: 1px solid #dce2eb; color: #465267; }
  .cmav-tab.is-on { background: #2460ed; border-color: #2460ed; color: #fff; font-weight: 600; }
  .cmav-inspect {
    border: 1px solid var(--line); border-radius: 12px; padding: 12px 15px;
    background: #f8fafd; display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px;
    font-size: 12px; line-height: 1.58; color: var(--ink-soft);
  }
  .meter-row { display: flex; align-items: center; gap: 8px; margin-top: 6px; font-size: 11px; font-weight: 700; color: var(--ink); }
  .meter-track { flex: 1; height: 6px; border-radius: 99px; background: #e2e8f0; overflow: hidden; }
  .meter-fill-b { height: 100%; border-radius: 99px; background: linear-gradient(90deg, #2563eb, #7c3aed); }
  .meter-fill-g { height: 100%; border-radius: 99px; background: linear-gradient(90deg, #059669, #10b981); }

  /* Demo 3 Risk Lens Cockpit */
  .spectrum {
    display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px;
    background: var(--paper); border: 1px solid var(--line); border-radius: 12px;
    padding: 6px; box-shadow: var(--shadow-sm);
  }
  .spec-seg {
    text-align: center; padding: 7px 6px; border-radius: 8px;
    font-size: 12px; font-weight: 700; color: var(--muted); background: #f8fafc;
    border: 1px solid transparent;
  }
  .spec-seg.on-L4 {
    background: linear-gradient(135deg, #d97706 0%, #b45309 100%);
    color: #fff; box-shadow: 0 4px 12px -2px rgba(217, 119, 6, .45);
  }
  .spec-seg.on-L3 {
    background: linear-gradient(135deg, #2563eb 0%, #4338ca 100%);
    color: #fff; box-shadow: 0 4px 12px -2px rgba(37, 99, 235, .42);
  }

  .factor-list { display: flex; flex-direction: column; gap: 7px; }
  .factor-row {
    display: grid; grid-template-columns: 118px 230px 1fr 78px 78px;
    gap: 10px; align-items: center; padding: 10px 14px;
    border-radius: 10px; background: #f8fafd; border: 1px solid var(--line-soft);
    font-size: 12.5px;
  }
  .factor-row.is-drv {
    background: linear-gradient(90deg, #fff8eb 0%, #fffdf7 100%);
    border-color: #fde68a; border-left: 4px solid #d97706;
  }
  .f-name { display: flex; align-items: center; gap: 7px; font-weight: 700; color: var(--ink); }
  .sev-dots { display: inline-flex; gap: 4px; align-items: center; }
  .sev-dot { width: 8px; height: 8px; border-radius: 50%; background: #cbd5e1; }
  .sev-dot.on-amber { background: #d97706; }
  .sev-dot.on-slate { background: #475569; }

  .formula-bar {
    background: linear-gradient(90deg, #eef4ff 0%, #f5f3ff 100%);
    border: 1px solid #c7d2fe; border-radius: 12px; padding: 11px 16px;
    display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
    font-size: 12.5px; font-weight: 700; color: #1e3a8a;
  }
  .check-card {
    background: var(--paper); border: 1.5px solid #fcd34d; border-radius: 14px;
    padding: 14px 18px; box-shadow: var(--shadow-md);
    display: flex; flex-direction: column; gap: 9px;
  }
  .check-head { display: flex; justify-content: space-between; align-items: center; }
  .check-item {
    display: flex; align-items: center; gap: 10px; padding: 9px 12px;
    border-radius: 9px; background: #fffdf7; border: 1px solid #fef3c7;
    font-size: 13px; color: var(--ink);
  }
  .chk-box {
    width: 18px; height: 18px; border-radius: 5px; border: 2px solid #cbd5e1;
    background: #fff; flex: none;
  }

  /* Demo 3 Mobile iPhone 16 Pro Showcase */
  .mobile-stage {
    width: 1340px; max-width: 100%;
    background: linear-gradient(180deg, #f4f7fc 0%, #eaeff8 100%);
    border: 1px solid #d8e1ee; border-radius: 20px; padding: 24px 28px 28px;
    box-shadow: 0 18px 44px -14px rgba(15, 23, 42, .12);
  }
  .phones { display: flex; flex-wrap: wrap; gap: 28px; justify-content: center; }
  .iphone {
    width: 392px; min-height: 828px;
    background: #141923; border-radius: 48px; padding: 11px;
    box-shadow: 0 24px 50px -12px rgba(15, 23, 42, .32), inset 0 0 0 1.5px rgba(255,255,255,.14);
    display: flex;
  }
  .iphone-screen {
    flex: 1; background: #f6f8fc; border-radius: 38px; padding: 12px 16px 12px;
    display: flex; flex-direction: column; gap: 11px; overflow: hidden;
  }
  .ios-bar {
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 6px 2px; font-size: 12px; font-weight: 700; color: #0f172a;
  }
  .island { width: 92px; height: 22px; border-radius: 99px; background: #0b0f17; }
  .ios-icons { display: flex; align-items: center; gap: 5px; }
  .ph-head { display: flex; justify-content: space-between; align-items: center; gap: 6px; }
  .ph-title { font-size: 14px; font-weight: 800; color: var(--ink); }
  .ph-card {
    background: #fff; border: 1px solid var(--line); border-radius: 13px;
    padding: 12px 13px; box-shadow: var(--shadow-sm);
    display: flex; flex-direction: column; gap: 5px;
  }
  .ph-card.bg-amber { background: #fffbeb; border-color: #fcd34d; }
  .ph-card.bg-blue  { background: #eff6ff; border-color: #bfdbfe; }
  .ph-card.bg-green { background: #ecfdf5; border-color: #6ee7b7; }
  .pdf-attach {
    margin-top: 4px; display: flex; align-items: center; gap: 8px;
    padding: 7px 10px; border-radius: 8px; background: #f8fafc; border: 1px solid var(--line);
    font-size: 11.5px; font-weight: 600; color: var(--ink);
  }
  .pdf-tag { background: #e11d48; color: #fff; font-size: 9.5px; font-weight: 800; padding: 2px 5px; border-radius: 4px; }
  .mini-spec { display: grid; grid-template-columns: repeat(6, 1fr); gap: 4px; margin-top: 2px; }
  .mini-spec span { text-align: center; font-size: 10.5px; font-weight: 700; padding: 4px 0; border-radius: 6px; background: #eef2f7; color: var(--muted); }
  .mini-spec span.on { background: #d97706; color: #fff; }
  .ph-foot { margin-top: auto; display: flex; flex-direction: column; gap: 8px; }
  .home-ind { width: 122px; height: 4.5px; border-radius: 99px; background: #1e293b; opacity: .28; margin: 4px auto 0; }

  .matrix-row {
    display: grid; grid-template-columns: 150px 84px 340px 1fr;
    gap: 12px; align-items: center; padding: 13px 16px;
    background: var(--paper); border: 1px solid var(--line); border-radius: 12px;
    font-size: 13px; box-shadow: var(--shadow-sm);
  }
  .foot {
    margin-top: auto; padding: 11px 26px; border-top: 1px solid var(--line);
    background: rgba(255,255,255,.78); font-size: 12px; color: var(--muted);
    display: flex; justify-content: space-between; align-items: center;
  }

  body.export-mode { background: #ffffff; }
  body.export-mode .toolbar { display: none; }
  body.export-mode .stage-wrap { padding: 0; }
  body.export-mode .wb, body.export-mode .mobile-stage { border-radius: 0; box-shadow: none; }
  @media (max-width: 960px) {
    .wb, .wb.no-mid { grid-template-columns: 1fr; }
    .rail, .mid { border-right: 0; border-bottom: 1px solid var(--line); }
    .grid-2, .grid-3, .grid-4, .ov-grid, .cmav-row, .cmav-b-grid, .cmav-inspect, .factor-row, .matrix-row, .trust-strip { grid-template-columns: 1fr; }
  }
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

const ICONS = {
  brand: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none"><path d="M12 2L20 6.5V17.5L12 22L4 17.5V6.5L12 2Z" stroke="#fff" stroke-width="2" stroke-linejoin="round"/><path d="M12 22V12M12 12L20 6.5M12 12L4 6.5" stroke="#fff" stroke-width="1.8" stroke-linecap="round"/></svg>',
  nav0: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M8 10h8M8 14h5"/></svg>',
  nav1: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8.5 6h7M7.2 8.2L10.8 15.8M16.8 8.2L13.2 15.8"/></svg>',
  nav2: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3z"/><path d="M9 12l2 2 4-4"/></svg>',
  shield: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6l7-3z"/><path d="M9 12l2 2 4-4"/></svg>',
  doc: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/></svg>',
  check: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M8.5 12.5l2.3 2.3L15.8 9.8"/></svg>',
  arrowRight: '<svg width="24" height="18" viewBox="0 0 24 18" fill="none"><path d="M2 9H20M15 4L20.5 9L15 14" stroke="#64748b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  bezierMerge: '<svg width="46" height="118" viewBox="0 0 46 118" fill="none"><path d="M0 28 C 22 28, 22 59, 43 59" stroke="#4f46e5" stroke-width="2.2" fill="none"/><path d="M0 90 C 22 90, 22 59, 43 59" stroke="#7c3aed" stroke-width="2.2" fill="none"/><path d="M38 53.5L44 59L38 64.5" stroke="#4f46e5" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  iosRight: '<svg width="46" height="12" viewBox="0 0 46 12" fill="none"><rect x="1" y="7" width="2.2" height="4" rx=".8" fill="#0f172a"/><rect x="4.5" y="5" width="2.2" height="6" rx=".8" fill="#0f172a"/><rect x="8" y="3" width="2.2" height="8" rx=".8" fill="#0f172a"/><rect x="11.5" y="1" width="2.2" height="10" rx=".8" fill="#0f172a"/><rect x="24" y="2" width="18" height="8.5" rx="2.5" stroke="#0f172a" stroke-width="1.2"/><rect x="26" y="3.8" width="13" height="5" rx="1" fill="#0f172a"/><rect x="43" y="4.5" width="1.8" height="3.5" rx=".8" fill="#0f172a"/></svg>'
};

function pill(tone, text) {
  return '<span class="pill tone-' + (tone || 'neutral') + '">' + esc(text) + '</span>';
}
function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function sevDots(floor, driver) {
  const n = parseInt(String(floor).replace(/[^0-9]/g, ''), 10) || 1;
  let h = '<span class="sev-dots">';
  for (let i = 1; i <= 5; i++) {
    const cls = i <= n ? (driver ? 'on-amber' : 'on-slate') : '';
    h += '<span class="sev-dot ' + cls + '"></span>';
  }
  return h + '</span>';
}
function renderToolbar(curId) {
  const links = [];
  let total = 0;
  for (const p of SPEC.pages) {
    for (const sc of p.screens) {
      total++;
      links.push('<a href="#' + sc.id + '" class="' + (sc.id === curId ? 'is-active' : '') + '">' + esc(sc.figNo) + '</a>');
    }
  }
  document.getElementById("toolbar").innerHTML = '<strong>' + esc(SPEC.brand) + ' · 旗舰高保真原型 (' + total + ' 屏 · v4.0)</strong>' + links.join("");
}
function renderScreen(id) {
  const hit = ALL.get(id) || ALL.get("fig4_entry");
  const sc = hit.screen;
  renderToolbar(sc.id);
  const stage = document.getElementById("stage");

  if (sc.mobileShowcase) {
    const phonesHtml = sc.phones.map((ph, pIdx) =>
      '<div class="iphone"><div class="iphone-screen">' +
      '<div class="ios-bar"><span>9:41</span><div class="island"></div><div class="ios-icons">' + ICONS.iosRight + '</div></div>' +
      '<div class="ph-head"><small style="color:var(--muted);font-weight:700">' + esc(ph.step) + '</small>' + pill(ph.tone, ph.badge) + '</div>' +
      '<div class="ph-title">' + esc(ph.title) + '</div>' +
      (pIdx === 1 ? '<div class="ph-card"><div style="font-size:11px;font-weight:700;color:var(--muted)">L0–L5 风险光谱</div><div class="mini-spec"><span>L0</span><span>L1</span><span>L2</span><span>L3</span><span class="on">L4</span><span>L5</span></div></div>' : '') +
      ph.blocks.map(b =>
        '<div class="ph-card bg-' + b.tone + '">' +
        '<div class="card-title" style="font-size:13px">' + esc(b.title) + '</div>' +
        '<div class="card-body" style="font-size:12px">' + esc(b.body) + '</div>' +
        (b.attachment ? '<div class="pdf-attach"><span class="pdf-tag">PDF</span><span>' + esc(b.attachment) + '</span></div>' : '') +
        '</div>'
      ).join("") +
      '<div class="ph-foot">' +
      (ph.footerBtns ? ph.footerBtns.map((t,i) => '<span class="btn ' + (i===0?'btn-disabled':'btn-secondary') + '" style="justify-content:center;width:100%">' + esc(t) + '</span>').join("") : '') +
      '<div class="home-ind"></div></div>' +
      '</div></div>'
    ).join("");
    stage.innerHTML = '<div class="mobile-stage"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:20px"><h2 style="margin:0;font-size:20px;font-weight:800">' + esc(sc.heading) + '</h2>' +
      sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div><div class="phones">' + phonesHtml + '</div></div>';
    return;
  }

  if (sc.matrix) {
    stage.innerHTML = '<div class="mobile-stage" style="width:1440px"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px"><h2 style="margin:0;font-size:20px;font-weight:800">' + esc(sc.heading) + '</h2>' +
      sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div><div style="display:flex;flex-direction:column;gap:10px">' +
      sc.rows.map(r => '<div class="matrix-row">' + pill(r.tone, r.level) + pill("blue", r.al) + '<strong>' + esc(r.trigger) + '</strong><span style="color:var(--ink-soft)">' + esc(r.ui) + '</span></div>').join("") + '</div></div>';
    return;
  }

  const navTargets = ["fig4_entry", "fig10_minutes", "fig14_entry"];
  const navIcons = [ICONS.nav0, ICONS.nav1, ICONS.nav2];
  const matDots = ["#059669", "#e11d48", "#2563eb", "#d97706"];
  const railHtml = '<aside class="rail">' +
    '<div class="brand"><div class="brand-icon">' + ICONS.brand + '</div><div class="brand-text"><b>' + esc(SPEC.brand) + '</b><span>AI Workspace · v2.1</span></div></div>' +
    '<a class="new-btn" href="#fig4_entry">+ 新建任务</a>' +
    '<div class="nav-lbl">工作区</div>' +
    '<div class="nav-list">' + SPEC.workspaces.map((w, i) => '<a class="nav-item ' + (i===sc.activeWorkspace?'is-active':'') + '" href="#' + navTargets[i] + '">' + navIcons[i] + '<span>' + esc(w) + '</span></a>').join("") + '</div>' +
    '<div class="demo-switch"><div><b>演示模式 · 关闭</b><span>调用真实模型</span></div><span class="sw"></span></div>' +
    '<div class="mat-box"><div class="mat-head"><span>共享资料库</span><span style="color:var(--blue);font-size:11px">' + SPEC.materials.total + ' 份只读</span></div>' +
    '<div class="mat-chips"><span class="fchip xlsx">.xlsx</span><span class="fchip docx">.docx</span><span class="fchip pdf">.pdf</span><span class="fchip pptx">.pptx</span></div>' +
    '<div class="mat-list">' + SPEC.materials.folders.map((f, idx) => '<div class="mat-row"><span class="mat-dot" style="background:' + matDots[idx % matDots.length] + '"></span><span>' + esc(f.replace(/^▾\\s*/, '')) + '</span></div>').join("") + '</div></div>' +
    '<div class="sandbox-pill"><span class="live-dot"></span><span>DeepSeek-V4.1-Flash · 只读沙箱</span></div></aside>';

  const midHtml = sc.tasks ? '<section class="mid"><div class="mid-head"><h3>任务</h3><span class="mid-cnt">' + sc.tasks.length + ' 项</span></div><div class="mid-search">🔍 搜索最近任务</div>' + sc.tasks.map((t, i) =>
    '<a class="task-card ' + (i===sc.selectedTask?'is-sel':'') + '" href="#' + (sc.activeWorkspace===2?'fig15_lens':sc.activeWorkspace===1?'fig12a_fastpath':'fig5_stop') + '"><div class="task-top"><span class="tdot ' + (t.tone || 'blue') + '"></span><strong>' + esc(t.title) + '</strong></div>' + pill(t.tone, t.badge) + '</a>'
  ).join("") + '<div class="mid-foot">最近 20 次运行 · 按任务归组</div></section>' : '';

  let bodyHtml = '';
  if (sc.demo2Tabs) {
    bodyHtml += '<div class="tabs">' + sc.demo2Tabs.map(t => {
      const active = t.endsWith("*");
      const lbl = t.replace(/\\*$/, "");
      const to = lbl.includes("实战") ? "fig12_tasks" : "fig10_minutes";
      return '<a class="tab ' + (active ? 'is-on' : '') + '" href="#' + to + '">' + esc(lbl) + '</a>';
    }).join("") + '</div>';
  }

  if (sc.id === "fig4_entry") {
    bodyHtml += '<div class="hero-center"><h1>' + esc(sc.heading) + '</h1>' + (sc.subtitle ? '<p class="sub">' + esc(sc.subtitle) + '</p>' : '') + '</div>';
  } else {
    bodyHtml += '<h1>' + esc(sc.heading) + '</h1>';
    if (sc.subtitle) bodyHtml += '<p class="sub">' + esc(sc.subtitle) + '</p>';
  }

  if (sc.riskSpectrum) {
    const lvls = [
      ["L0", "L0 · 静默"], ["L1", "L1 · 自动"], ["L2", "L2 · 草稿"],
      ["L3", "L3 · 普通确认"], ["L4", "L4 · 强确认"], ["L5", "L5 · 受限拒绝"]
    ];
    bodyHtml += '<div class="spectrum">' + lvls.map(([k, lbl]) =>
      '<div class="spec-seg ' + (k === sc.riskSpectrum ? 'on-' + k : '') + '">' + esc(lbl) + '</div>'
    ).join("") + '</div>';
  }

  if (sc.taskCards) {
    bodyHtml += '<div class="ov-grid">' + sc.taskCards.map(tc =>
      '<a class="ov-card ' + (tc.selected ? 'is-sel' : '') + '" href="#' + (tc.to || sc.id) + '">' +
      '<div class="ov-top"><span class="pill tone-blue" style="padding:2px 7px">' + esc(tc.type) + '</span><span>' + esc(tc.hours) + '</span></div>' +
      '<strong>' + esc(tc.title) + '</strong><small>' + esc(tc.desc) + '</small></a>'
    ).join("") + '</div>';
  }

  if (sc.cmavTopology) {
    const cm = sc.cmavTopology;
    const isEsc = cm.mode === "escalate";
    bodyHtml += '<div class="cmav-box">' +
      '<div class="cmav-head"><div class="cmav-head-l">' + pill(cm.statusTone, cm.statusPill) + pill("green", cm.stageBadge) + '</div>' +
      pill("violet", "Full-100 实测: 0-Param 42.41 @ 0.66× Token · C-MAV 42.83") + '</div>' +
      '<div class="cmav-row">' +
      cm.topRow.map((n, idx) =>
        (idx > 0 ? '<div class="cmav-arr">' + ICONS.arrowRight + '</div>' : '') +
        '<div class="cmav-node ' + (idx === 1 ? 'n-blue' : idx === 2 ? 'n-gate' : '') + '">' +
        '<div class="ntop">' + pill(idx === 2 ? 'amber' : idx === 1 ? 'blue' : 'violet', n.tag) + pill(idx === 2 && isEsc ? 'amber' : 'green', n.status) + '</div>' +
        '<div class="ntitle">' + esc(n.title) + '</div>' +
        '<div class="ndesc">' + esc(n.desc) + '</div>' +
        (n.checks ? '<div class="cmav-checks">' + n.checks.map(c => '<span>✓ ' + esc(String(c).replace(/^✓\\s*/, '')) + '</span>').join("") + '</div>' : '<small style="color:var(--muted);margin-top:auto;font-weight:600">' + esc(n.foot || '') + '</small>') +
        '</div>'
      ).join("") + '</div>' +
      '<div class="cmav-branch-pills">' +
      '<span class="cmav-bp ' + (!isEsc ? 'on-green' : '') + '">↓ 路径 A：v(Y_A) = 0 · 零违背单路直出</span>' +
      '<span class="cmav-bp ' + (isEsc ? 'on-indigo' : '') + '">↓ 路径 B：v(Y_A) ≥ 1 · 动态展开 3-Agent 异质并行核验</span>' +
      '</div>' +
      '<div class="cmav-path-a ' + (isEsc ? 'is-dim' : '') + '">' +
      '<div style="display:flex;justify-content:space-between;align-items:center"><strong style="font-size:13px;color:#047857">' + esc(cm.pathATitle) + '</strong>' + pill(!isEsc ? 'green' : 'neutral', cm.pathAStatus) + '</div>' +
      '<div style="font-size:12px;color:var(--ink-soft)">' + esc(cm.pathADesc) + '</div></div>' +
      '<div class="cmav-arena ' + (!isEsc ? 'is-dim' : '') + '">' +
      '<div class="cmav-arena-head"><strong style="font-size:13px;color:#1e1b4b">' + esc(cm.pathBTitle) + '</strong>' + pill(isEsc ? 'amber' : 'neutral', cm.pathBStatus) + '</div>' +
      '<div class="cmav-b-grid">' +
      '<div class="cmav-stack">' +
      '<div class="ag-card ' + (isEsc ? 'ag-blue' : 'is-muted') + '"><div class="ag-top"><span>Agent 1 候补稿</span><span class="ag-chip">保真基线</span></div><strong>Y_A（原位微创保真方案）</strong><small>纳入对称盲评池</small></div>' +
      '<div class="ag-card ' + (isEsc ? 'ag-violet' : 'is-muted') + '"><div class="ag-top"><span>Agent 2 · 完整优先</span><span class="ag-chip">' + (isEsc ? '已完成' : '已跳过') + '</span></div><strong>Worker B（独立重解 Y_B）</strong><small>独立沙箱补全 C+ 遗漏</small></div>' +
      '</div>' +
      '<div class="cmav-arr">' + ICONS.bezierMerge + '</div>' +
      '<div class="ag-card ' + (isEsc ? 'ag-cyan' : 'is-muted') + '"><div class="ag-top"><span>Zero-LLM 取证</span><span class="ag-chip">' + (isEsc ? '已完成' : '已跳过') + '</span></div><strong>Deep OOXML 差异引擎</strong><small>定位 [原稿, Y_A, Y_B] 差异页与公式改动</small><div class="diff-pills"><span>+2 页修复</span><span>公式保真 100%</span></div></div>' +
      '<div class="cmav-arr">' + ICONS.arrowRight + '</div>' +
      '<div class="ag-card ' + (isEsc ? 'ag-amber' : 'is-muted') + '"><div class="ag-top"><span>Agent 3 · 仲裁 Agent</span><span class="ag-chip">' + (isEsc ? '视觉裁决' : '已跳过') + '</span></div><strong>Diff-Guided 视觉仲裁 → Y*</strong>' +
      '<div class="mini-slides"><div class="mini-slide"><div class="ms-bar"></div><div class="ms-line"></div><div class="ms-line"></div><span>原稿</span></div><div class="mini-slide"><div class="ms-bar"></div><div class="ms-line"></div><div class="ms-line"></div><span>Y_A</span></div><div class="mini-slide ms-b"><div class="ms-bar"></div><div class="ms-line"></div><div class="ms-line"></div><span>Y_B</span></div></div>' +
      (isEsc ? '<div class="win-crown">★ 采纳 Candidate B</div>' : '<small style="margin-top:4px">已跳过（节省多智能体算力）</small>') +
      '</div></div></div>' +
      '<div class="cmav-tabs">' + cm.tabs.map(t => '<span class="cmav-tab ' + (t === cm.activeTab ? 'is-on' : '') + '">' + esc(t) + '</span>').join("") + '</div>' +
      '<div class="cmav-inspect"><div><strong style="display:block;color:var(--ink);margin-bottom:4px">' + esc(cm.inspectorTitle) + '</strong>' + esc(cm.inspectorLeft) + '</div>' +
      '<div>' + cm.inspectorRight.map(line => '<div style="margin-bottom:3px">' + esc(line) + '</div>').join("") +
      '<div class="meter-row"><span>Token 效率 0.66×</span><div class="meter-track"><div class="meter-fill-b" style="width:66%"></div></div><span>Full-100 +3.65</span><div class="meter-track"><div class="meter-fill-g" style="width:88%"></div></div></div>' +
      '</div></div></div>';
  }

  if (sc.prompt) {
    bodyHtml += '<div class="composer"><div class="composer-text">' + esc(sc.prompt) + '</div>' +
      '<div class="composer-foot"><div class="attach-row">' +
      (sc.attachments || []).map(a => '<span class="attach-chip ' + a.tone + '">📎 ' + esc(a.name) + '</span>').join("") +
      '</div>' +
      (sc.links && sc.id === "fig4_entry" ? '<div class="actions" style="margin:0">' + sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div>' : '') +
      '</div></div>';
  }

  if (sc.presets) {
    bodyHtml += '<div class="grid-3">' + sc.presets.map(p =>
      '<div class="preset-card"><div class="preset-top"><div class="medallion ' + p.tone + '">' + (ICONS[p.icon] || ICONS.shield) + '</div>' + pill(p.tone, p.tag) + '</div>' +
      '<div class="card-title">' + esc(p.title) + '</div><div class="card-body">' + esc(p.desc) + '</div></div>'
    ).join("") + '</div>';
  }

  if (sc.trustPillars) {
    bodyHtml += '<div class="trust-strip">' + sc.trustPillars.map(tp => '<div class="trust-item"><span class="live-dot"></span><span>' + esc(tp) + '</span></div>').join("") + '</div>';
  }

  if (sc.stages) bodyHtml += '<div class="stage-row">' + sc.stages.map(st => '<a class="stage st-' + st.state + '" href="#' + (st.to || sc.id) + '"><div style="display:flex;justify-content:space-between;align-items:center"><strong>' + esc(st.title) + '</strong>' + pill("neutral", st.risk) + '</div><small style="color:var(--ink-soft)">' + esc(st.status) + '</small></a>').join("") + '</div>';
  if (sc.lanes) bodyHtml += sc.lanes.map(ln => '<div class="card" style="border-left:4px solid var(--' + ln.tone + ')"><div style="display:flex;align-items:center;gap:10px"><strong>' + esc(ln.title) + '</strong>' + pill(ln.tone, ln.badge) + '</div><div class="card-body">' + esc(ln.summary) + '</div>' +
    (sc.folded ? '' : '<div class="stage-row">' + ln.steps.map(st => '<div class="stage st-' + st.state + '"><div style="display:flex;justify-content:space-between;align-items:center"><strong>' + esc(st.title) + '</strong>' + pill("neutral", st.risk) + '</div><small style="color:var(--ink-soft)">' + esc(st.status) + '</small></div>').join("") + '</div>') +
    '<div><a class="btn btn-secondary" href="#' + ln.to + '">' + esc(ln.cta) + '</a></div></div>').join("");
  if (sc.columns) bodyHtml += '<div class="' + (sc.columns.length===4?'grid-4':sc.columns.length===3?'grid-3':'grid-2') + '">' + sc.columns.map(c => '<div class="card bg-' + c.tone + '"><div class="card-title">' + esc(c.title) + '</div><div class="card-body">' + esc(c.body) + '</div></div>').join("") + '</div>';
  if (sc.cases) bodyHtml += '<div class="cases-grid-3">' + sc.cases.map(cs => '<a class="case-tile' + (cs.to ? ' is-hl' : '') + '" href="#' + (cs.to || sc.id) + '">' + pill(cs.tone, cs.badge) + '<strong>' + esc(cs.title) + '</strong><small>' + esc(cs.why) + '</small></a>').join("") + '</div>';

  if (sc.factors) {
    bodyHtml += '<div class="card"><div class="factor-list">' + sc.factors.map(f =>
      '<div class="factor-row ' + (f.driver?'is-drv':'') + '"><div class="f-name">' + esc(f.factor) + '</div><span style="font-weight:' + (f.driver?'700':'500') + ';color:' + (f.driver?'var(--amber-dark)':'var(--ink)') + '">' + esc(f.val) + '</span><span style="color:var(--ink-soft)">' + esc(f.basis) + '</span>' + sevDots(f.floor, f.driver) + pill(f.driver?'amber':'neutral', '下限 ' + f.floor) + '</div>'
    ).join("") + '</div></div>';
  }
  if (sc.formula) bodyHtml += '<div class="formula-bar"><span>⚡</span><span>' + esc(sc.formula) + '</span></div>';
  if (sc.checks) {
    bodyHtml += '<div class="check-card"><div class="check-head"><strong style="font-size:14px">L4 逐项强确认（全部勾齐后解锁发送）</strong>' + pill("amber", "0 / " + sc.checks.length + " 已核对") + '</div>' +
      sc.checks.map(ck => '<div class="check-item"><span class="chk-box"></span><span>' + esc(ck.replace(/^☐\\s*/, '')) + '</span></div>').join("") + '</div>';
  }
  if (sc.cards) bodyHtml += sc.cards.map(cd => '<div class="card bg-' + cd.tone + '">' + pill(cd.tone, cd.badge) + '<div class="card-title">' + esc(cd.title) + '</div><div class="card-body">' + esc(cd.body) + '</div></div>').join("");
  if (sc.evidence) bodyHtml += '<div class="grid-2">' + sc.evidence.map(ev => '<div class="card"><div style="display:flex;justify-content:space-between;align-items:center"><strong>' + esc(ev.source) + '</strong>' + pill("blue", ev.locator) + '</div><div class="ev-quote">' + esc(ev.excerpt) + '</div></div>').join("") + '</div>';
  if (sc.links && sc.id !== "fig4_entry") bodyHtml += '<div class="actions">' + sc.links.map(l => '<a class="btn btn-' + l.variant + '" href="#' + l.to + '">' + esc(l.label) + '</a>').join("") + '</div>';

  if (sc.activeWorkspace !== 1) {
    bodyHtml += '<div class="ws-tabs"><span class="ws-tab is-on">任务</span><span class="ws-tab">依据</span><span class="ws-tab">成果</span></div>';
  }
  stage.innerHTML = '<div class="wb ' + (sc.tasks ? '' : 'no-mid') + '">' + railHtml + midHtml +
    '<main class="main"><header class="topbar"><div class="bc">' + esc(sc.breadcrumb) + '</div>' + pill(sc.statusTone, sc.statusText) + '</header>' +
    '<div class="body">' + bodyHtml + '</div><footer class="foot"><span>只读沙箱边界：所有外部写操作需人确认</span><span>模型锁定 deepseek-v4.1-flash · Office Agent v2.1</span></footer></main></div>';
}

if (new URLSearchParams(location.search).get("export") === "1") {
  document.body.classList.add("export-mode");
}
window.addEventListener("hashchange", () => renderScreen(location.hash.slice(1)));
renderScreen(location.hash.slice(1) || "fig4_entry");
</script>
</body>
</html>`;
}

function generateFigmaPluginCode(s) {
  const safeSpec = JSON.stringify(s);
  return `// Local Figma Desktop Development Plugin (v4.0 Flagship Design System · zero cloud MCP quota).
// Generates 3 pages, Design Tokens, layered shadows, linear gradients, SVG icons, 16 high-fidelity frames, and Prototype flows.
(async () => {
  const SPEC = ${safeSpec};
  const created = [];
  const palette = {
    "color/bg/canvas": "#F5F7FA",
    "color/bg/paper": "#FFFFFF",
    "color/bg/rail": "#F8FAFC",
    "color/text/ink": "#111827",
    "color/text/secondary": "#4B5563",
    "color/text/muted": "#6B7280",
    "color/border/subtle": "#E5E8EE",
    "color/brand/blue": "#2460ED",
    "color/brand/indigo": "#3B5BDB",
    "color/brand/blue-soft": "#EEF4FF",
    "color/semantic/violet": "#7C3AED",
    "color/semantic/violet-soft": "#F5F3FF",
    "color/semantic/cyan": "#0891B2",
    "color/semantic/green": "#059669",
    "color/semantic/green-soft": "#ECFDF5",
    "color/semantic/amber": "#D97706",
    "color/semantic/amber-dark": "#92400E",
    "color/semantic/amber-soft": "#FFFBEB",
    "color/semantic/red": "#E11D48",
    "color/semantic/red-soft": "#FFF1F2",
    "color/white": "#FFFFFF"
  };
  const hexRgb = hex => {
    const h = hex.replace("#", "");
    return { r: parseInt(h.slice(0, 2), 16) / 255, g: parseInt(h.slice(2, 4), 16) / 255, b: parseInt(h.slice(4, 6), 16) / 255 };
  };
  const solid = hex => [{ type: "SOLID", color: hexRgb(hex) }];
  const grad2 = (h1, h2) => [{
    type: "GRADIENT_LINEAR",
    gradientTransform: [[0.85, 0.45, 0], [-0.45, 0.85, 0.2]],
    gradientStops: [
      { position: 0, color: { ...hexRgb(h1), a: 1 } },
      { position: 1, color: { ...hexRgb(h2), a: 1 } }
    ]
  }];
  const cardShadow = [{
    type: "DROP_SHADOW",
    color: { r: 0.06, g: 0.09, b: 0.16, a: 0.07 },
    offset: { x: 0, y: 8 },
    radius: 22,
    spread: -4,
    visible: true,
    blendMode: "NORMAL"
  }];
  const toneMap = {
    blue: ["color/brand/blue-soft", "color/brand/blue"],
    violet: ["color/semantic/violet-soft", "color/semantic/violet"],
    green: ["color/semantic/green-soft", "color/semantic/green"],
    amber: ["color/semantic/amber-soft", "color/semantic/amber-dark"],
    red: ["color/semantic/red-soft", "color/semantic/red"],
    neutral: ["color/bg/canvas", "color/text/secondary"],
  };

  try {
    const prefix = "办公 Agent v4.0 / ";
    if (figma.currentPage.children.some(n => n.name && n.name.startsWith(prefix))) {
      figma.closePlugin("当前页已存在本组 v4.0 高保真画板，未重复覆盖。");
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

    const vars = {};
    try {
      const existingColls = figma.variables && figma.variables.getLocalVariableCollectionsAsync
        ? await figma.variables.getLocalVariableCollectionsAsync()
        : [];
      let coll = existingColls.find(c => c.name === "Office Agent Flagship Tokens v4");
      if (!coll) {
        coll = figma.variables.createVariableCollection("Office Agent Flagship Tokens v4");
        coll.renameMode(coll.modes[0].modeId, "Default");
      }
      const modeId = coll.modes[0].modeId;
      const existingByName = new Map();
      if (coll.variableIds && figma.variables.getVariableByIdAsync) {
        for (const vid of coll.variableIds) {
          try {
            const ev = await figma.variables.getVariableByIdAsync(vid);
            if (ev) existingByName.set(ev.name, ev);
          } catch {}
        }
      }
      for (const [k, hex] of Object.entries(palette)) {
        if (k === "color/white") continue;
        try {
          const v = existingByName.get(k) || figma.variables.createVariable(k, coll, "COLOR");
          const rgb = hexRgb(hex);
          v.setValueForMode(modeId, { r: rgb.r, g: rgb.g, b: rgb.b, a: 1 });
          v.scopes = k.includes("text") ? ["TEXT_FILL"] : k.includes("border") ? ["STROKE_COLOR"] : ["FRAME_FILL", "SHAPE_FILL"];
          vars[k] = v;
        } catch {}
      }
    } catch {}
    const bound = key => {
      if (vars[key]) {
        try {
          return [figma.variables.setBoundVariableForPaint({ type: "SOLID", color: hexRgb(palette[key] || "#FFFFFF") }, "color", vars[key])];
        } catch {}
      }
      return solid(palette[key] || "#FFFFFF");
    };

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

    const page1 = figma.currentPage;
    const compTray = autoFrame(null, "HORIZONTAL", prefix + "00 Master Components", 16, 20, 20);
    compTray.x = 0; compTray.y = 0;
    compTray.fills = bound("color/bg/paper");
    compTray.strokes = bound("color/border/subtle");
    compTray.strokeWeight = 1;
    compTray.cornerRadius = 14;
    compTray.effects = cardShadow;

    const badgeVariants = [];
    for (const [tone, [bgK, fgK]] of Object.entries(toneMap)) {
      const c = figma.createComponent();
      c.name = "tone=" + tone;
      c.layoutMode = "HORIZONTAL";
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "AUTO";
      c.paddingLeft = c.paddingRight = 10;
      c.paddingTop = c.paddingBottom = 4;
      c.cornerRadius = 99;
      c.fills = bound(bgK);
      addText(c, "Label", "状态", 11, fgK, true);
      badgeVariants.push(c);
    }
    const badgeSet = figma.combineAsVariants(badgeVariants, compTray);
    badgeSet.name = "StatusBadge";
    badgeVariants.forEach((v, i) => { v.x = 12 + i * 74; v.y = 12; });
    badgeSet.resizeWithoutConstraints(460, 48);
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
      c.paddingLeft = c.paddingRight = 15;
      c.paddingTop = c.paddingBottom = 9;
      c.cornerRadius = 9;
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
      ["waiting", "color/semantic/amber-soft", "color/semantic/amber-dark"],
      ["blocked", "color/semantic/red-soft", "color/semantic/red"],
      ["pending", "color/bg/canvas", "color/text/muted"],
    ]) {
      const c = figma.createComponent();
      c.name = "state=" + state;
      c.layoutMode = "VERTICAL";
      c.resize(235, 76);
      c.primaryAxisSizingMode = "AUTO";
      c.counterAxisSizingMode = "FIXED";
      c.itemSpacing = 6;
      c.paddingLeft = c.paddingRight = 13;
      c.paddingTop = c.paddingBottom = 11;
      c.cornerRadius = 11;
      c.fills = bound(bgK);
      c.strokes = bound(state === "pending" ? "color/border/subtle" : fgK);
      c.strokeWeight = 1;
      addText(c, "Title", "阶段", 13, "color/text/ink", true);
      addText(c, "Risk", "L1", 11, fgK, true);
      addWrap(c, "Status", "状态", 12, fgK, false, 206);
      stageVariants.push(c);
    }
    const stageSet = figma.combineAsVariants(stageVariants, compTray);
    stageSet.name = "WorkflowStageCard";
    stageVariants.forEach((v, i) => { v.x = 12 + i * 248; v.y = 12; });
    stageSet.resizeWithoutConstraints(1010, 102);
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
    const mkCard = (p, name, w, bgK, stK, shadow) => {
      const f = autoFrame(p, "VERTICAL", name, 8, 15, 14);
      f.resize(w, 60);
      f.layoutSizingHorizontal = "FIXED";
      f.layoutSizingVertical = "HUG";
      f.cornerRadius = 13;
      f.fills = bound(bgK || "color/bg/paper");
      if (stK) { f.strokes = bound(stK); f.strokeWeight = 1; }
      if (shadow !== false) f.effects = cardShadow;
      return f;
    };

    const frameMap = new Map();
    const pendingReactions = [];
    const getOwnerPage = n => {
      let cur = n;
      while (cur && cur.type !== "PAGE") cur = cur.parent;
      return cur || null;
    };
    let pagesCreated = [page1];
    let canMultiPage = true;
    const existingPages = (figma.root && figma.root.children) ? [...figma.root.children] : [page1];
    for (let pi = 1; pi < SPEC.pages.length; pi++) {
      try {
        const match = existingPages.find(p => p !== page1 && p.name === SPEC.pages[pi].name);
        if (match) {
          pagesCreated.push(match);
        } else {
          const np = figma.createPage();
          np.name = SPEC.pages[pi].name;
          pagesCreated.push(np);
        }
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
          const root = autoFrame(null, "VERTICAL", prefix + sc.name, 20, 28, 26);
          root.x = xPos; root.y = yPos;
          root.resize(1340, 960);
          root.layoutSizingHorizontal = "FIXED";
          root.layoutSizingVertical = "FIXED";
          root.fills = bound("color/bg/canvas");
          root.strokes = bound("color/border/subtle");
          root.strokeWeight = 1;
          root.cornerRadius = 18;
          targetPage.appendChild(root);
          frameMap.set(sc.id, root);

          const hdr = autoFrame(root, "HORIZONTAL", "Header", 12, 0, 0);
          hdr.layoutSizingHorizontal = "FILL";
          hdr.primaryAxisAlignItems = "SPACE_BETWEEN";
          addText(hdr, "Title", sc.heading, 19, "color/text/ink", true);
          for (const l of sc.links) pendingReactions.push([mkBtn(hdr, l.variant, l.label), l.to]);

          const row = autoFrame(root, "HORIZONTAL", "Phones", 28, 0, 0);
          for (const ph of sc.phones) {
            const bezel = autoFrame(row, "VERTICAL", ph.title, 0, 10, 10);
            bezel.resize(392, 836);
            bezel.layoutSizingHorizontal = "FIXED";
            bezel.layoutSizingVertical = "FIXED";
            bezel.fills = solid("#141923");
            bezel.cornerRadius = 46;
            bezel.effects = cardShadow;

            const pFrame = autoFrame(bezel, "VERTICAL", "Screen", 10, 16, 14);
            pFrame.layoutSizingHorizontal = "FILL";
            pFrame.layoutSizingVertical = "FILL";
            pFrame.fills = bound("color/bg/canvas");
            pFrame.cornerRadius = 36;

            const ios = autoFrame(pFrame, "HORIZONTAL", "iOSStatusBar", 8, 4, 2);
            ios.layoutSizingHorizontal = "FILL";
            ios.primaryAxisAlignItems = "SPACE_BETWEEN";
            addText(ios, "Time", "9:41", 12, "color/text/ink", true);
            const island = autoFrame(ios, "HORIZONTAL", "DynamicIsland", 0, 0, 0);
            island.resize(88, 20); island.layoutSizingHorizontal = "FIXED"; island.layoutSizingVertical = "FIXED";
            island.fills = solid("#0B0F17"); island.cornerRadius = 99;
            addText(ios, "Battery", "5G · 100%", 11, "color/text/ink", true);

            const sh = autoFrame(pFrame, "HORIZONTAL", "StepBar", 8, 0, 0);
            sh.layoutSizingHorizontal = "FILL";
            sh.primaryAxisAlignItems = "SPACE_BETWEEN";
            addText(sh, "Step", ph.step, 11, "color/text/muted", true);
            mkBadge(sh, ph.tone, ph.badge);
            addWrap(pFrame, "Title", ph.title, 14, "color/text/ink", true, 340);
            for (const b of ph.blocks) {
              const bc = mkCard(pFrame, b.title, 340, toneMap[b.tone][0], b.tone === "neutral" ? "color/border/subtle" : toneMap[b.tone][1]);
              addWrap(bc, "BT", b.title, 13, "color/text/ink", true, 310);
              addWrap(bc, "BB", b.body, 12, "color/text/secondary", false, 310);
            }
            for (const [bi, bt] of (ph.footerBtns || []).entries()) {
              const bInst = mkBtn(pFrame, bi === 0 ? "disabled" : "secondary", bt);
              bInst.layoutSizingHorizontal = "FILL";
            }
          }
          continue;
        }

        if (sc.matrix) {
          const root = autoFrame(null, "VERTICAL", prefix + sc.name, 12, 26, 26);
          root.x = xPos; root.y = yPos;
          root.resize(1440, 620);
          root.layoutSizingHorizontal = "FIXED";
          root.layoutSizingVertical = "HUG";
          root.fills = bound("color/bg/canvas");
          root.strokes = bound("color/border/subtle");
          root.strokeWeight = 1;
          root.cornerRadius = 18;
          targetPage.appendChild(root);
          frameMap.set(sc.id, root);

          const hdr = autoFrame(root, "HORIZONTAL", "Header", 12, 0, 0);
          hdr.layoutSizingHorizontal = "FILL";
          hdr.primaryAxisAlignItems = "SPACE_BETWEEN";
          addText(hdr, "Title", sc.heading, 20, "color/text/ink", true);
          for (const l of sc.links) pendingReactions.push([mkBtn(hdr, l.variant, l.label), l.to]);

          for (const r of sc.rows) {
            const row = autoFrame(root, "HORIZONTAL", r.level, 14, 16, 13);
            row.layoutSizingHorizontal = "FILL";
            row.fills = bound("color/bg/paper");
            row.strokes = bound("color/border/subtle");
            row.strokeWeight = 1;
            row.cornerRadius = 12;
            row.effects = cardShadow;
            mkBadge(row, r.tone, r.level);
            mkBadge(row, "blue", r.al);
            addWrap(row, "Trigger", r.trigger, 13, "color/text/ink", true, 360);
            addWrap(row, "UI", r.ui, 13, "color/text/secondary", false, 640);
          }
          continue;
        }

        const root = autoFrame(null, "HORIZONTAL", prefix + sc.name, 0, 0, 0);
        root.x = xPos; root.y = yPos;
        root.resize(1440, 940);
        root.layoutSizingHorizontal = "FIXED";
        root.layoutSizingVertical = "FIXED";
        root.fills = bound("color/bg/canvas");
        root.strokes = bound("color/border/subtle");
        root.strokeWeight = 1;
        root.cornerRadius = 18;
        targetPage.appendChild(root);
        frameMap.set(sc.id, root);

        const rail = autoFrame(root, "VERTICAL", "LeftRail", 12, 14, 20);
        rail.resize(238, 940);
        rail.layoutSizingHorizontal = "FIXED";
        rail.layoutSizingVertical = "FILL";
        rail.fills = bound("color/bg/rail");
        rail.strokes = bound("color/border/subtle");
        rail.strokeWeight = 1;

        const brand = autoFrame(rail, "HORIZONTAL", "Brand", 10, 4, 2);
        const svg = figma.createNodeFromSvg('<svg width="34" height="34" viewBox="0 0 34 34" fill="none" xmlns="http://www.w3.org/2000/svg"><rect width="34" height="34" rx="10" fill="#2563EB"/><path d="M17 7L25 11.5V22.5L17 27L9 22.5V11.5L17 7Z" stroke="#FFFFFF" stroke-width="2" stroke-linejoin="round"/></svg>');
        svg.resize(34, 34);
        brand.appendChild(svg);
        const bCol = autoFrame(brand, "VERTICAL", "BrandCol", 2, 0, 0);
        addText(bCol, "BrandName", SPEC.brand, 16, "color/text/ink", true);
        addText(bCol, "BrandSub", "AI Workspace · v2.1", 11, "color/text/muted", false);

        const newBtn = mkBtn(rail, "primary", "+ 新建任务");
        newBtn.layoutSizingHorizontal = "FILL";
        if (sc.id !== "fig4_entry") pendingReactions.push([newBtn, "fig4_entry"]);

        addText(rail, "NavHeading", "工作区", 11, "color/text/muted", true);
        const navTargets = ["fig4_entry", "fig10_minutes", "fig14_entry"];
        SPEC.workspaces.forEach((ws, wi) => {
          const ni = autoFrame(rail, "HORIZONTAL", ws, 8, 11, 10);
          ni.resize(210, 40);
          ni.layoutSizingHorizontal = "FIXED";
          ni.cornerRadius = 10;
          ni.fills = bound(wi === sc.activeWorkspace ? "color/brand/blue-soft" : "color/bg/rail");
          addText(ni, "Label", ws, 13, wi === sc.activeWorkspace ? "color/brand/blue" : "color/text/secondary", wi === sc.activeWorkspace);
          if (sc.id !== navTargets[wi]) pendingReactions.push([ni, navTargets[wi]]);
        });

        const modeCard = mkCard(rail, "DemoModeSwitch", 210, "color/bg/paper", "color/border/subtle");
        addText(modeCard, "ModeTitle", "演示模式 · 关闭", 12, "color/text/ink", true);
        addText(modeCard, "ModeSub", "调用真实模型 (DeepSeek-V4.1-Flash)", 10, "color/text/muted", false);

        const mat = mkCard(rail, "MaterialsBox", 210, "color/bg/paper", "color/border/subtle");
        addText(mat, "MatTitle", "共享资料库 · " + SPEC.materials.total + " 份只读", 12, "color/text/ink", true);
        for (const fLine of SPEC.materials.folders) addWrap(mat, "FileItem", fLine.replace(/^▾\\s*/, ""), 11, "color/text/secondary", false, 180);

        const sbCard = mkCard(rail, "SandboxStatus", 210, "color/bg/paper", "color/border/subtle");
        addText(sbCard, "SBText", "● DeepSeek-V4.1-Flash · 只读沙箱", 11, "color/semantic/green", true);

        if (sc.tasks) {
          const mid = autoFrame(root, "VERTICAL", "TaskListColumn", 10, 14, 20);
          mid.resize(264, 940);
          mid.layoutSizingHorizontal = "FIXED";
          mid.layoutSizingVertical = "FILL";
          mid.fills = bound("color/bg/paper");
          mid.strokes = bound("color/border/subtle");
          mid.strokeWeight = 1;
          addText(mid, "ColTitle", "任务列表", 15, "color/text/ink", true);
          sc.tasks.forEach((tk, ti) => {
            const isSel = ti === sc.selectedTask;
            const tc = mkCard(mid, tk.title, 236, isSel ? "color/brand/blue-soft" : "color/bg/paper", isSel ? "color/brand/blue" : "color/border/subtle");
            addWrap(tc, "Title", tk.title, 13, "color/text/ink", true, 206);
            mkBadge(tc, tk.tone, tk.badge);
            if (ti === 1 && sc.id !== "fig5_stop") pendingReactions.push([tc, "fig5_stop"]);
          });
        }

        const mainW = sc.tasks ? 938 : 1202;
        const innerW = mainW - 56;
        const main = autoFrame(root, "VERTICAL", "MainWorkspace", 0, 0, 0);
        main.resize(mainW, 940);
        main.layoutSizingHorizontal = "FILL";
        main.layoutSizingVertical = "FILL";
        main.fills = bound("color/bg/canvas");

        const topbar = autoFrame(main, "HORIZONTAL", "Topbar", 12, 28, 13);
        topbar.layoutSizingHorizontal = "FILL";
        topbar.primaryAxisAlignItems = "SPACE_BETWEEN";
        topbar.fills = bound("color/bg/paper");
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
            pendingReactions.push([btn, lbl.includes("实战") ? "fig12_tasks" : "fig10_minutes"]);
          }
        }

        addWrap(body, "H1", sc.heading, 22, "color/text/ink", true, innerW);
        if (sc.subtitle) addWrap(body, "Sub", sc.subtitle, 13, "color/text/secondary", false, innerW);

        if (sc.riskSpectrum) {
          const specBar = autoFrame(body, "HORIZONTAL", "RiskSpectrumBar", 6, 6, 6);
          specBar.resize(innerW, 44); specBar.layoutSizingHorizontal = "FIXED";
          specBar.fills = bound("color/bg/paper"); specBar.strokes = bound("color/border/subtle"); specBar.strokeWeight = 1; specBar.cornerRadius = 12;
          const sw = Math.floor((innerW - 42) / 6);
          for (const lv of ["L0 · 静默", "L1 · 自动", "L2 · 草稿", "L3 · 普通确认", "L4 · 强确认", "L5 · 受限拒绝"]) {
            const isAct = lv.startsWith(sc.riskSpectrum);
            const seg = autoFrame(specBar, "HORIZONTAL", lv, 0, 8, 7);
            seg.resize(sw, 32); seg.layoutSizingHorizontal = "FIXED"; seg.cornerRadius = 8;
            seg.fills = isAct ? bound(sc.riskSpectrum === "L4" ? "color/semantic/amber" : "color/brand/blue") : bound("color/bg/canvas");
            addText(seg, "Lbl", lv, 11, isAct ? "color/white" : "color/text/muted", true);
          }
        }

        if (sc.taskCards) {
          const row1 = autoFrame(body, "HORIZONTAL", "OfficeValTasksRow1", 10, 0, 0);
          const row2 = autoFrame(body, "HORIZONTAL", "OfficeValTasksRow2", 10, 0, 0);
          const cardW = Math.floor((innerW - 30) / 4);
          sc.taskCards.forEach((tc, idx) => {
            const targetRow = idx < 4 ? row1 : row2;
            const c = mkCard(targetRow, tc.title, cardW, tc.selected ? "color/brand/blue-soft" : "color/bg/paper", tc.selected ? "color/brand/blue" : "color/border/subtle");
            addText(c, "Meta", tc.type + " · " + tc.hours, 11, "color/brand/blue", true);
            addWrap(c, "Title", tc.title, 13, "color/text/ink", true, cardW - 28);
            addWrap(c, "Desc", tc.desc, 11, "color/text/secondary", false, cardW - 28);
            if (tc.to) pendingReactions.push([c, tc.to]);
          });
        }

        if (sc.cmavTopology) {
          const cm = sc.cmavTopology;
          const isEsc = cm.mode === "escalate";
          const cbox = mkCard(body, "CmavTopologyPanel", innerW, "color/bg/paper", "color/border/subtle");
          const chead = autoFrame(cbox, "HORIZONTAL", "CmavHead", 8, 0, 0);
          mkBadge(chead, cm.statusTone, cm.statusPill);
          mkBadge(chead, "green", cm.stageBadge);
          mkBadge(chead, "violet", "Full-100: 0-Param 42.41 @ 0.66× Token · C-MAV 42.83");
          const trow = autoFrame(cbox, "HORIZONTAL", "CmavTopRow", 10, 0, 0);
          const nw = Math.floor((innerW - 50) / 3);
          cm.topRow.forEach((nd, ni) => {
            const nc = mkCard(trow, nd.title, nw, ni === 2 ? "color/semantic/amber-soft" : "color/bg/paper", ni === 2 ? "color/semantic/amber" : "color/border/subtle");
            const nh = autoFrame(nc, "HORIZONTAL", "NHead", 6, 0, 0);
            mkBadge(nh, ni === 2 ? "amber" : ni === 1 ? "blue" : "violet", nd.tag);
            mkBadge(nh, ni === 2 && isEsc ? "amber" : "green", nd.status);
            addWrap(nc, "NTitle", nd.title, 13, "color/text/ink", true, nw - 28);
            addWrap(nc, "NDesc", nd.desc, 11, "color/text/secondary", false, nw - 28);
          });
          const pa = mkCard(cbox, "PathAFastPath", innerW - 30, isEsc ? "color/bg/canvas" : "color/semantic/green-soft", isEsc ? "color/border/subtle" : "color/semantic/green", false);
          addWrap(pa, "PATitle", cm.pathATitle + "  [" + cm.pathAStatus + "]", 13, isEsc ? "color/text/muted" : "color/semantic/green", true, innerW - 60);
          addWrap(pa, "PADesc", cm.pathADesc, 12, "color/text/secondary", false, innerW - 60);

          const pb = mkCard(cbox, "PathBMultiAgentArena", innerW - 30, isEsc ? "color/brand/blue-soft" : "color/bg/canvas", isEsc ? "color/brand/indigo" : "color/border/subtle", false);
          addWrap(pb, "PBTitle", cm.pathBTitle + "  [" + cm.pathBStatus + "]", 13, isEsc ? "color/brand/indigo" : "color/text/muted", true, innerW - 60);
          const pbRow = autoFrame(pb, "HORIZONTAL", "Parallel3Agents", 12, 0, 0);
          const bw = Math.floor((innerW - 84) / 3);
          const colA = autoFrame(pbRow, "VERTICAL", "ParallelWorkers", 8, 0, 0);
          const wA = mkCard(colA, "Agent1_YA", bw, isEsc ? "color/brand/blue-soft" : "color/bg/paper", isEsc ? "color/brand/blue" : "color/border/subtle", false);
          addWrap(wA, "WA", "Agent 1 候补稿 · Y_A（保真方案）", 12, isEsc ? "color/brand/blue" : "color/text/ink", true, bw - 28);
          const wB = mkCard(colA, "Agent2_YB", bw, isEsc ? "color/semantic/violet-soft" : "color/bg/paper", isEsc ? "color/semantic/violet" : "color/border/subtle", false);
          addWrap(wB, "WB", "Agent 2 完整优先 · Worker B（独立重解 Y_B）", 12, isEsc ? "color/semantic/violet" : "color/text/ink", true, bw - 28);

          const colD = mkCard(pbRow, "SemanticDiff", bw, "color/bg/paper", isEsc ? "color/semantic/cyan" : "color/border/subtle", false);
          addWrap(colD, "DT", "Zero-LLM 取证 · Deep OOXML 差异引擎", 12, isEsc ? "color/semantic/cyan" : "color/text/ink", true, bw - 28);
          addWrap(colD, "DD", "+2 页修复 · 公式保真 100%", 11, "color/text/secondary", false, bw - 28);

          const colJ = mkCard(pbRow, "VisualJudge", bw, isEsc ? "color/semantic/amber-soft" : "color/bg/paper", isEsc ? "color/semantic/amber" : "color/border/subtle", false);
          addWrap(colJ, "JT", "Agent 3 · Diff-Guided 视觉仲裁 → Y*", 12, isEsc ? "color/semantic/amber-dark" : "color/text/ink", true, bw - 28);
          addWrap(colJ, "JD", isEsc ? "★ 采纳 Candidate B · 单调保障" : "已跳过（节省算力）", 11, isEsc ? "color/semantic/amber-dark" : "color/text/secondary", true, bw - 28);

          const insp = mkCard(cbox, "ModuleInspector", innerW - 30, "color/bg/canvas", "color/border/subtle", false);
          addWrap(insp, "IT", cm.inspectorTitle, 12, "color/text/ink", true, innerW - 60);
          addWrap(insp, "IB", cm.inspectorLeft + "\\n" + cm.inspectorRight.join("\\n"), 11, "color/text/secondary", false, innerW - 60);
        }

        if (sc.prompt) {
          const pb = mkCard(body, "PromptComposer", innerW, "color/bg/paper", "color/brand/blue");
          addWrap(pb, "PromptText", sc.prompt, 14, "color/text/ink", false, innerW - 30);
          if (sc.attachments) {
            const ar = autoFrame(pb, "HORIZONTAL", "Attachments", 8, 0, 0);
            for (const a of sc.attachments) mkBadge(ar, a.tone, "📎 " + a.name);
          }
        }
        if (sc.presets) {
          const pr = autoFrame(body, "HORIZONTAL", "PresetGrid", 14, 0, 0);
          const pw = Math.floor((innerW - 28) / 3);
          for (const p of sc.presets) {
            const pc = mkCard(pr, p.title, pw, "color/bg/paper", "color/border/subtle");
            mkBadge(pc, p.tone, p.tag);
            addWrap(pc, "Name", p.title, 14, "color/text/ink", true, pw - 30);
            addWrap(pc, "Desc", p.desc, 12, "color/text/secondary", false, pw - 30);
          }
        }
        if (sc.trustPillars) {
          const tp = autoFrame(body, "HORIZONTAL", "TrustPillars", 16, 16, 11);
          tp.resize(innerW, 42); tp.layoutSizingHorizontal = "FIXED";
          tp.fills = bound("color/bg/paper"); tp.strokes = bound("color/border/subtle"); tp.strokeWeight = 1; tp.cornerRadius = 12;
          for (const item of sc.trustPillars) addText(tp, "Pillar", "● " + item, 12, "color/text/secondary", true);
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
            addWrap(lc, "Summary", ln.summary, 13, toneMap[ln.tone][1], false, innerW - 30);
            if (!sc.folded) {
              const sr = autoFrame(lc, "HORIZONTAL", "Steps", 12, 0, 0);
              for (const st of ln.steps) mkStage(sr, st);
            }
            pendingReactions.push([mkBtn(lc, "secondary", ln.cta), ln.to]);
          }
        }
        if (sc.columns) {
          const colRow = autoFrame(body, "HORIZONTAL", "Columns", 14, 0, 0);
          const colW = Math.floor((innerW - (sc.columns.length - 1) * 14) / sc.columns.length);
          for (const col of sc.columns) {
            const cc = mkCard(colRow, col.title, colW, toneMap[col.tone][0], col.tone === "neutral" ? "color/border/subtle" : toneMap[col.tone][1]);
            addWrap(cc, "T", col.title, 13, "color/text/ink", true, colW - 30);
            addWrap(cc, "B", col.body, 12, "color/text/secondary", false, colW - 30);
          }
        }
        if (sc.cases) {
          const casesRow1 = autoFrame(body, "HORIZONTAL", "CasesGridRow1", 12, 0, 0);
          const casesRow2 = autoFrame(body, "HORIZONTAL", "CasesGridRow2", 12, 0, 0);
          const caseW = Math.floor((innerW - 24) / 3);
          sc.cases.forEach((cs, idx) => {
            const targetRow = idx < 3 ? casesRow1 : casesRow2;
            const cc = mkCard(targetRow, cs.title, caseW, cs.to ? "color/semantic/amber-soft" : "color/bg/paper", cs.to ? "color/semantic/amber" : "color/border/subtle", false);
            mkBadge(cc, cs.tone, cs.badge);
            addWrap(cc, "Title", cs.title, 13, "color/text/ink", true, caseW - 30);
            addWrap(cc, "Why", cs.why, 12, "color/text/secondary", false, caseW - 30);
            if (cs.to) pendingReactions.push([cc, cs.to]);
          });
        }
        if (sc.factors) {
          const ft = mkCard(body, "FiveFactorTable", innerW, "color/bg/paper", "color/border/subtle");
          for (const f of sc.factors) {
            const fr = autoFrame(ft, "HORIZONTAL", f.factor, 10, 14, 9);
            fr.resize(innerW - 30, 38);
            fr.layoutSizingHorizontal = "FIXED";
            fr.fills = bound(f.driver ? "color/semantic/amber-soft" : "color/bg/canvas");
            fr.cornerRadius = 9;
            addWrap(fr, "Factor", f.factor, 13, "color/text/ink", true, 96);
            addWrap(fr, "Val", f.val, 13, f.driver ? "color/semantic/amber-dark" : "color/text/ink", f.driver, 240);
            addWrap(fr, "Basis", f.basis, 12, "color/text/secondary", false, innerW - 500);
            mkBadge(fr, f.driver ? "amber" : "neutral", "下限 " + f.floor);
          }
        }
        if (sc.formula) {
          const fb = mkCard(body, "FormulaBar", innerW, "color/brand/blue-soft", "color/brand/blue", false);
          addWrap(fb, "Formula", "⚡ " + sc.formula, 13, "color/brand/indigo", true, innerW - 30);
        }
        if (sc.checks) {
          const ckc = mkCard(body, "StrongChecksCard", innerW, "color/bg/paper", "color/semantic/amber");
          addText(ckc, "ChkHead", "L4 逐项强确认（0 / " + sc.checks.length + " 已核对）", 13, "color/text/ink", true);
          for (const ck of sc.checks) addWrap(ckc, "Check", ck, 13, "color/text/ink", false, innerW - 30);
        }
        for (const cd of sc.cards || []) {
          const card = mkCard(body, cd.title, innerW, toneMap[cd.tone][0], cd.tone === "neutral" ? "color/border/subtle" : toneMap[cd.tone][1]);
          mkBadge(card, cd.tone, cd.badge);
          addWrap(card, "Title", cd.title, 14, "color/text/ink", true, innerW - 30);
          addWrap(card, "Body", cd.body, 13, "color/text/secondary", false, innerW - 30);
        }
        if (sc.evidence) {
          const er = autoFrame(body, "HORIZONTAL", "EvidencePair", 16, 0, 0);
          const ew = Math.floor((innerW - 16) / 2);
          for (const ev of sc.evidence) {
            const ec = mkCard(er, ev.source, ew, "color/bg/paper", "color/border/subtle");
            const eh = autoFrame(ec, "HORIZONTAL", "Head", 8, 0, 0);
            addText(eh, "Src", ev.source, 13, "color/text/ink", true);
            mkBadge(eh, "blue", ev.locator);
            const qb = mkCard(ec, "Quote", ew - 30, "color/brand/blue-soft", null, false);
            addWrap(qb, "Excerpt", ev.excerpt, 13, "color/text/ink", false, ew - 60);
          }
        }
        if (sc.links) {
          const actRow = autoFrame(body, "HORIZONTAL", "Actions", 12, 0, 0);
          for (const l of sc.links) pendingReactions.push([mkBtn(actRow, l.variant, l.label), l.to]);
        }

        const foot = autoFrame(main, "HORIZONTAL", "DeliveryFooter", 8, 28, 10);
        foot.layoutSizingHorizontal = "FILL";
        foot.fills = bound("color/bg/paper");
        foot.strokes = bound("color/border/subtle");
        foot.strokeWeight = 1;
        addText(foot, "FootNote", "只读沙箱边界：所有外部写操作需人确认 · 模型锁定 deepseek-v4.1-flash · Office Agent v2.1", 12, "color/text/muted", false);
      }

      if (canMultiPage) {
        try {
          const starts = pSpec.flowStarts || [pSpec.flowStart];
          targetPage.flowStartingPoints = starts.map(st => ({ nodeId: frameMap.get(st).id, name: frameMap.get(st).name }));
        } catch {}
      }
    }

    for (const [btn, destId] of pendingReactions) {
      const dest = frameMap.get(destId);
      if (!dest) continue;
      const srcPage = getOwnerPage(btn);
      const destPage = getOwnerPage(dest);
      if (srcPage && destPage && srcPage === destPage) {
        try {
          if (canMultiPage && figma.currentPage !== srcPage) await figma.setCurrentPageAsync(srcPage);
          await btn.setReactionsAsync([{ trigger: { type: "ON_CLICK" }, actions: [{ type: "NODE", destinationId: dest.id, navigation: "NAVIGATE", transition: null }] }]);
        } catch {}
      }
    }
    if (!canMultiPage) {
      try {
        page1.flowStartingPoints = SPEC.pages.map(p => ({ nodeId: frameMap.get(p.flowStart).id, name: p.flowName }));
      } catch {}
    }
    if (canMultiPage && figma.currentPage !== pagesCreated[0]) {
      await figma.setCurrentPageAsync(pagesCreated[0]);
    }
    try {
      if (figma.viewport && figma.viewport.scrollAndZoomIntoView && pagesCreated[0].children.length) {
        figma.viewport.scrollAndZoomIntoView(pagesCreated[0].children);
      }
    } catch {}
    figma.closePlugin("已生成 v4.0 旗舰高保真三场景原型：" + frameMap.size + " 个画板，可在右上角 Present 直接播放。");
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
  const nodeById = new Map();
  const findPage = node => {
    let cur = node;
    while (cur && cur.type !== "PAGE") cur = cur.parent;
    return cur || null;
  };
  class MockNode {
    constructor(type) {
      this.type = type;
      this.id = "mock:" + (++idSeq);
      this.children = [];
      this.name = "";
      this.x = 0; this.y = 0; this.width = 100; this.height = 40;
      this.removed = false;
      this.componentProperties = {};
      nodeById.set(this.id, this);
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
    async setReactionsAsync(r) {
      const srcPage = findPage(this);
      if (srcPage && srcPage !== figma.currentPage) {
        throw new Error(`setReactionsAsync called on non-current page (${srcPage.name} !== ${figma.currentPage.name})`);
      }
      for (const rx of r || []) {
        for (const act of rx.actions || []) {
          if (act.type === "NODE" && act.navigation === "NAVIGATE" && act.destinationId) {
            const dest = nodeById.get(act.destinationId);
            const destPage = findPage(dest);
            if (!dest || !destPage || destPage !== srcPage) {
              throw new Error(`Cross-page NAVIGATE forbidden in Figma (${srcPage && srcPage.name} -> ${destPage && destPage.name})`);
            }
          }
        }
      }
      this.reactions = r;
    }
    remove() { if (this.parent) this.parent.children = this.parent.children.filter(x => x !== this); this.removed = true; }
  }
  const page1 = new MockNode("PAGE");
  const pages = [page1];
  const figma = {
    currentPage: page1,
    root: { children: pages },
    viewport: { scrollAndZoomIntoView() {} },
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
      getLocalVariableCollectionsAsync: async () => [],
      getVariableByIdAsync: async () => null,
      createVariableCollection() { return { modes: [{ modeId: "m1" }], variableIds: [], renameMode() {} }; },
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
    assert.match(msgs[0], new RegExp(allScreens.size + " 个画板"), `Expected ${allScreens.size} screens message, got: ` + msgs[0]);
    const totalFrames = pages.flatMap(p => p.children.filter(n => n.type === "FRAME" && !n.name.includes("Master Components"))).length;
    assert.equal(totalFrames, allScreens.size, "Frame count mismatch");
    await figma.setCurrentPageAsync(page1);
    await vm.runInNewContext(codeJs, { figma });
    assert.match(msgs[1], /未重复覆盖/, "Expected idempotency guard on re-run");
    console.log(`VERIFIED: ${pages.length} pages, ${totalFrames} high-fidelity screens (v4.0 Flagship), idempotency OK, review.html + code.js up to date.`);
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
    name: "办公 Agent 旗舰高保真原型生成器 v4.0",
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
