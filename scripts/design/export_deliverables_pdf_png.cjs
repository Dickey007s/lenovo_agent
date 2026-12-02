/**
 * Exports:
 * 1. All 16 Figma v3.0 screens -> high-DPI PNGs in docs/设计方案/figma/office-agent-v21-local/exports/png/
 * 2. Combined 16-page landscape PDF -> docs/设计方案/figma/office-agent-v21-local/exports/办公Agent_Figma高保真交互原型_v3.0.pdf
 * 3. Handbook v1.1 Markdown -> docs/design/submission/人机共驾设计指导手册_v1.1.pdf
 * 4. Case Library v1.2 Markdown -> docs/design/submission/边界情形与接管案例库_v1.2.pdf
 */
const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("../../apps/web/node_modules/@playwright/test");

const ROOT = path.resolve(__dirname, "../..");
const FIGMA_DIR = path.join(ROOT, "docs/设计方案/figma/office-agent-v21-local");
const PNG_DIR = path.join(FIGMA_DIR, "exports/png");
const FIGMA_PDF = path.join(FIGMA_DIR, "exports/办公Agent_Figma高保真交互原型_v3.0.pdf");
const SUB_DIR = path.join(ROOT, "docs/design/submission");

function esc(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function inlineMd(text) {
  let s = esc(text);
  s = s.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<span class="md-link">$1</span>');
  s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, "<em>$1</em>");
  return s;
}

function mdToHtml(mdText) {
  const lines = mdText.replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }

    // Headings
    const hm = line.match(/^(#{1,4})\s+(.*)$/);
    if (hm) {
      const lvl = hm[1].length;
      out.push(`<h${lvl}>${inlineMd(hm[2].trim())}</h${lvl}>`);
      i++;
      continue;
    }

    // GFM Table
    if (line.trim().startsWith("|") && i + 1 < lines.length && /^\|\s*[-:]+/.test(lines[i + 1].trim())) {
      const parseRow = (r) =>
        r
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((c) => c.trim());
      const headers = parseRow(line);
      i += 2;
      const bodyRows = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        bodyRows.push(parseRow(lines[i]));
        i++;
      }
      out.push("<table><thead><tr>" + headers.map((h) => `<th>${inlineMd(h)}</th>`).join("") + "</tr></thead><tbody>");
      for (const row of bodyRows) {
        out.push("<tr>" + headers.map((_, ci) => `<td>${inlineMd(row[ci] ?? "")}</td>`).join("") + "</tr>");
      }
      out.push("</tbody></table>");
      continue;
    }

    // Unordered list (supports 1-level nesting with 2 spaces)
    if (/^\s*-\s+/.test(line)) {
      out.push("<ul>");
      while (i < lines.length && /^\s*-\s+/.test(lines[i])) {
        const m = lines[i].match(/^(\s*)-\s+(.*)$/);
        const indent = m[1].length;
        if (indent >= 2) {
          out.push(`<li class="sub-li">${inlineMd(m[2].trim())}</li>`);
        } else {
          out.push(`<li>${inlineMd(m[2].trim())}</li>`);
        }
        i++;
      }
      out.push("</ul>");
      continue;
    }

    // Ordered list
    if (/^\d+\.\s+/.test(line)) {
      out.push("<ol>");
      while (i < lines.length && /^\d+\.\s+/.test(lines[i])) {
        const m = lines[i].match(/^\d+\.\s+(.*)$/);
        out.push(`<li>${inlineMd(m[1].trim())}</li>`);
        i++;
      }
      out.push("</ol>");
      continue;
    }

    // Figure caption line (*图 X ...*)
    if (/^\*图\s*\d+/.test(line.trim()) && line.trim().endsWith("*")) {
      out.push(`<div class="fig-cap">${esc(line.trim().slice(1, -1))}</div>`);
      i++;
      continue;
    }

    // Normal paragraph
    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^#{1,4}\s+/.test(lines[i]) &&
      !lines[i].trim().startsWith("|") &&
      !/^\s*-\s+/.test(lines[i]) &&
      !/^\d+\.\s+/.test(lines[i])
    ) {
      paraLines.push(lines[i].trim());
      i++;
    }
    out.push(`<p>${inlineMd(paraLines.join(" "))}</p>`);
  }
  return out.join("\n");
}

function wrapDocHtml(title, subtitle, bodyHtml) {
  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<title>${esc(title)}</title>
<style>
  @page { size: A4; margin: 18mm 16mm 18mm 16mm; }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif;
    color: #243040;
    font-size: 10pt;
    line-height: 1.65;
  }
  .doc-banner {
    border-left: 5px solid #124A8C;
    background: #F3F7FC;
    padding: 12px 16px;
    border-radius: 0 8px 8px 0;
    margin-bottom: 18px;
  }
  .doc-banner .org { font-size: 8.5pt; color: #5B6B80; letter-spacing: 0.4px; }
  .doc-banner .meta { font-size: 9pt; color: #124A8C; font-weight: 700; margin-top: 3px; }
  h1 { font-size: 20pt; color: #0F2E5A; margin: 0 0 8px 0; border-bottom: 2px solid #124A8C; padding-bottom: 8px; }
  h2 { font-size: 13.5pt; color: #124A8C; margin: 20px 0 8px 0; padding-left: 9px; border-left: 4px solid #2460ED; page-break-after: avoid; }
  h3 { font-size: 11.2pt; color: #163A66; margin: 14px 0 6px 0; page-break-after: avoid; }
  h4 { font-size: 10.2pt; color: #2B4C7E; margin: 10px 0 4px 0; page-break-after: avoid; }
  p { margin: 5px 0 8px 0; text-align: justify; }
  ul, ol { margin: 4px 0 10px 0; padding-left: 20px; }
  li { margin: 3px 0; }
  li.sub-li { margin-left: 18px; list-style-type: circle; color: #3D4D63; }
  code { font-family: Consolas, Menlo, monospace; font-size: 8.8pt; background: #EEF3F9; color: #124A8C; padding: 1px 4px; border-radius: 3px; }
  .md-link { color: #124A8C; font-weight: 600; }
  .fig-cap {
    margin: 10px 0 12px 0;
    padding: 7px 12px;
    background: #F7F9FC;
    border: 1px dashed #B9CBE0;
    border-radius: 6px;
    text-align: center;
    font-size: 9pt;
    color: #4A5D75;
    font-weight: 600;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px 0;
    font-size: 8.8pt;
    line-height: 1.5;
  }
  thead { display: table-header-group; }
  tr { page-break-inside: avoid; }
  th {
    background: #124A8C;
    color: #FFFFFF;
    font-weight: 700;
    text-align: left;
    padding: 6px 8px;
    border: 1px solid #124A8C;
  }
  td {
    padding: 5.5px 8px;
    border: 1px solid #CFDCEB;
    vertical-align: top;
  }
  tbody tr:nth-child(even) td { background: #F8FAFD; }
</style>
</head>
<body>
<div class="doc-banner">
  <div class="org">CAAI-联想蓝天科研基金项目 · 协议编号 2025CAAI-LENOVO-02 · 华南理工大学</div>
  <div class="meta">${esc(subtitle)}</div>
</div>
${bodyHtml}
</body>
</html>`;
}

async function main() {
  fs.mkdirSync(PNG_DIR, { recursive: true });
  const spec = JSON.parse(fs.readFileSync(path.join(FIGMA_DIR, "spec.json"), "utf8"));
  const screens = spec.pages.flatMap((p) => p.screens.map((sc) => ({ pageName: p.name, ...sc })));

  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    // 1. Export all 16 Figma screens to high-DPI PNGs
    const ctx = await browser.newContext({ viewport: { width: 1460, height: 960 }, deviceScaleFactor: 2 });
    const page = await ctx.newPage();
    const exportedPngs = [];
    for (let idx = 0; idx < screens.length; idx++) {
      const sc = screens[idx];
      const url = pathToFileURL(path.join(FIGMA_DIR, "review.html")).href + `?export=1#${sc.id}`;
      await page.goto(url, { waitUntil: "networkidle" });
      await page.waitForTimeout(250);
      const dims = await page.evaluate(() => {
        const el = document.querySelector("#stage > div");
        if (!el) return { w: 1440, h: 920 };
        const r = el.getBoundingClientRect();
        return { w: Math.ceil(r.width), h: Math.ceil(r.height) };
      });
      await page.setViewportSize({ width: Math.max(1440, dims.w), height: Math.max(900, dims.h) });
      await page.waitForTimeout(150);
      const fname = `${String(idx + 1).padStart(2, "0")}_${sc.id}.png`;
      const outPath = path.join(PNG_DIR, fname);
      await page.locator("#stage > div").first().screenshot({ path: outPath });
      exportedPngs.push({ ...sc, fname, outPath });
      console.log(`Exported PNG [${idx + 1}/${screens.length}]: ${fname} (${dims.w}x${dims.h})`);
    }
    await ctx.close();

    // 2. Build combined 16-page landscape PDF of all Figma screens
    const deckHtml = `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
      @page { size: 338mm 190mm; margin: 0; }
      * { box-sizing: border-box; margin: 0; padding: 0; }
      body { font-family: "Microsoft YaHei", "Noto Sans SC", sans-serif; background: #fff; }
      .slide {
        width: 338mm; height: 190mm;
        page-break-after: always;
        display: flex; flex-direction: column;
        padding: 7mm 10mm 6mm 10mm;
        background: #F4F7FB;
      }
      .slide:last-child { page-break-after: auto; }
      .shead {
        display: flex; justify-content: space-between; align-items: center;
        padding-bottom: 4mm; margin-bottom: 4mm;
        border-bottom: 1.5px solid #CAD8E9;
      }
      .shead .left { display: flex; align-items: center; gap: 8px; }
      .shead .tag { background: #124A8C; color: #fff; font-size: 10pt; font-weight: 700; padding: 2px 9px; border-radius: 4px; }
      .shead h1 { font-size: 13pt; color: #12396A; }
      .shead .meta { font-size: 9pt; color: #5B6B80; }
      .img-wrap { flex: 1; display: flex; align-items: center; justify-content: center; overflow: hidden; }
      .img-wrap img { max-width: 100%; max-height: 100%; object-fit: contain; border-radius: 6px; box-shadow: 0 2px 12px rgba(18,32,56,0.10); }
    </style></head><body>` +
      exportedPngs
        .map(
          (item, i) => `<section class="slide">
        <header class="shead">
          <div class="left"><span class="tag">${esc(item.figNo)}</span><h1>${esc(item.name)}</h1></div>
          <div class="meta">${esc(item.pageName)} · ${i + 1} / ${exportedPngs.length}</div>
        </header>
        <div class="img-wrap"><img src="${pathToFileURL(item.outPath).href}" /></div>
      </section>`
        )
        .join("\n") +
      `</body></html>`;

    const pCtx = await browser.newContext();
    const pPage = await pCtx.newPage();
    const tmpDeckHtml = path.join(ROOT, "outputs/export-qa/figma-deck.html");
    fs.mkdirSync(path.dirname(tmpDeckHtml), { recursive: true });
    fs.writeFileSync(tmpDeckHtml, deckHtml, "utf8");
    await pPage.goto(pathToFileURL(tmpDeckHtml).href, { waitUntil: "networkidle" });
    await pPage.waitForTimeout(400);
    await pPage.pdf({
      path: FIGMA_PDF,
      width: "338mm",
      height: "190mm",
      printBackground: true,
      margin: { top: "0", right: "0", bottom: "0", left: "0" },
    });
    console.log(`Exported Figma PDF: ${FIGMA_PDF} (${(fs.statSync(FIGMA_PDF).size / 1048576).toFixed(2)} MB)`);

    // 3. Export Handbook v1.1 & Case Library v1.2 to publication-grade A4 PDFs
    const docs = [
      {
        md: path.join(SUB_DIR, "人机共驾设计指导手册_v1.1.md"),
        pdf: path.join(SUB_DIR, "人机共驾设计指导手册_v1.1.pdf"),
        title: "人机共驾设计指导手册 v1.1",
        sub: "《人机共驾设计指导手册》v1.1 · 配套提交文档",
      },
      {
        md: path.join(SUB_DIR, "边界情形与接管案例库_v1.2.md"),
        pdf: path.join(SUB_DIR, "边界情形与接管案例库_v1.2.pdf"),
        title: "边界情形与接管案例库 v1.2",
        sub: "《边界情形与接管案例库》v1.2 · 配套提交文档",
      },
    ];
    for (const d of docs) {
      const mdContent = fs.readFileSync(d.md, "utf8");
      const html = wrapDocHtml(d.title, d.sub, mdToHtml(mdContent));
      await pPage.setContent(html, { waitUntil: "networkidle" });
      await pPage.pdf({
        path: d.pdf,
        format: "A4",
        printBackground: true,
        displayHeaderFooter: true,
        headerTemplate: "<div></div>",
        footerTemplate: `<div style="width:100%;font-size:8pt;color:#697583;text-align:center;font-family:'Microsoft YaHei',sans-serif;">${esc(d.title)} · 第 <span class="pageNumber"></span> / <span class="totalPages"></span> 页</div>`,
        margin: { top: "18mm", right: "16mm", bottom: "18mm", left: "16mm" },
      });
      console.log(`Exported Doc PDF: ${path.basename(d.pdf)} (${(fs.statSync(d.pdf).size / 1048576).toFixed(2)} MB)`);
    }
    await pCtx.close();
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
