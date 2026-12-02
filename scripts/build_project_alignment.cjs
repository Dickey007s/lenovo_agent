const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');

const root = path.resolve(__dirname, '..');
const report = path.join(root, 'docs/reports/project-alignment-20261020');
const qa = path.join(root, 'outputs/project-alignment-20261020');
const pdf = path.join(root, 'output/pdf/办公Agent项目对齐说明书-手机阅读版-20261020.pdf');
const cli = 'C:/Users/73811/.codex/skills/answer-me-with-html/scripts/am.mjs';

async function main() {
  fs.mkdirSync(qa, { recursive: true });
  fs.mkdirSync(path.dirname(pdf), { recursive: true });
  const renderRecord = path.join(qa, 'render-path.txt');
  const args = [cli, 'render', path.join(report, 'index.md'), '--no-open', '--theme', 'shadcn', '--mode', 'light', '--style', 'off'];
  if (fs.existsSync(renderRecord)) {
    const prior = fs.readFileSync(renderRecord, 'utf8').trim();
    if (fs.existsSync(prior)) args.push('--replace', prior);
  }
  const result = execFileSync(process.execPath, args, { encoding: 'utf8' });
  console.log(result);
  const generated = result.match(/✓ (.+\.html)/)?.[1]?.trim();
  if (!generated) throw new Error('Renderer did not return a file');
  fs.copyFileSync(generated, path.join(report, 'index.html'));
  fs.writeFileSync(renderRecord, generated);

  const browser = await chromium.launch({ channel: 'msedge' });
  const errors = [], externalRequests = [], checks = [];
  try {
    const page = await browser.newPage();
    page.on('pageerror', e => errors.push(e.message));
    await page.route(/^https?:/, route => { externalRequests.push(route.request().url()); return route.abort(); });
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 1000 });
      await page.goto(pathToFileURL(path.join(report, 'index.html')).href);
      await page.evaluate(async () => {
        await document.fonts.ready;
        await Promise.all([...document.images].map(img => img.decode()));
      });
      expect(await page.locator('section.am-panel').count()).toBe(8);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      expect(overflow).toBeLessThanOrEqual(1);
      const clippedDiagrams = await page.locator('.am-diagram').evaluateAll(nodes =>
        nodes.filter(n => n.scrollWidth - n.clientWidth > 2).length);
      expect(clippedDiagrams).toBe(0);
      const localLinks = await page.locator('a[href]').evaluateAll(nodes => nodes.map(n => n.href).filter(h => h.startsWith('file:')));
      for (const link of localLinks) expect(fs.existsSync(fileURLToPath(new URL(link))), link).toBe(true);
      const sections = page.locator('section.am-panel');
      for (let i = 0; i < await sections.count(); i++) {
        await sections.nth(i).screenshot({ path: path.join(qa, `section-${i + 1}-${width}.png`) });
      }
      checks.push({ width, overflow, sections: await sections.count(), images: await page.locator('img').count(), localLinks: localLinks.length });
    }
    await page.setViewportSize({ width: 1100, height: 1000 });
    await page.evaluate(() => {
      document.querySelectorAll('details').forEach(node => { node.open = true; });
      document.querySelectorAll('a[href]').forEach(node => {
        const href = node.getAttribute('href');
        if (node.textContent.includes('下载手机阅读版 PDF')) node.parentElement.remove();
        else if (node.href.startsWith('file:') && !href?.startsWith('#')) node.removeAttribute('href');
      });
      // Keep a subsection heading with its following visual, not on the prior page.
      document.querySelectorAll('.am-panel-body > figure, .am-panel-body > .am-timeline, .am-panel-body > .am-tree').forEach(node => {
        const previous = node.previousElementSibling;
        const heading = previous?.lastElementChild;
        if (heading?.tagName === 'H3') node.prepend(heading);
      });
    });
    // Print-only narrow pages keep Chinese body text readable without desktop scaling.
    await page.addStyleTag({ content: `@media print {
      @page { size:110mm 190mm; margin:9mm 8mm 12mm; }
      html,body { margin:0!important; padding:0!important; background:white!important; }
      body { font-family:"Microsoft YaHei",sans-serif!important; color:#19232b!important; }
      .am-doc { padding:0!important; max-width:none!important; }
      .am-head { padding:0!important; margin:0 0 18px!important; width:auto!important; }
      .am-intro { max-width:none!important; width:auto!important; }
      .am-doc-layout { display:block!important; }
      .am-colophon,.am-toolbar,.am-reply-bar { display:none!important; }
      .am-toc { display:block!important; position:static!important; margin:16px 0 24px!important; break-inside:avoid; font-size:16px!important; }
      .am-toc a { padding:6px 0 6px 10px!important; }
      .am-panel { border:0!important; border-radius:0!important; box-shadow:none!important; overflow:visible!important; break-inside:auto!important; padding:0!important; margin:0!important; }
      .am-panel + .am-panel { break-before:auto; margin-top:24px!important; }
      .am-panel-head { display:block!important; break-after:avoid; break-inside:avoid!important; padding:0!important; }
      .am-panel-id { display:none!important; }
      .am-panel-head h2 { display:block!important; padding:0 0 8px!important; font-size:22px!important; line-height:1.45!important; }
      .am-panel-body { padding:0!important; }
      h1 { font-size:29px!important; line-height:1.4!important; }
      h2 { font-size:22px!important; break-inside:avoid!important; }
      h3 { font-size:18px!important; line-height:1.5!important; margin:18px 0 8px!important; break-after:avoid; break-inside:avoid; }
      p,li,td,th,blockquote { font-size:16px!important; line-height:1.75!important; letter-spacing:0!important; }
      p { margin:9px 0!important; orphans:3; widows:3; break-inside:avoid; }
      li { margin:6px 0!important; }
      .am-md ol { padding-inline-start:30px!important; }
      blockquote { margin:12px 0!important; padding:6px 10px!important; }
      a,code { overflow-wrap:anywhere!important; white-space:normal!important; }
      .am-md table { width:100%!important; table-layout:fixed!important; min-width:0!important; font-size:15px!important; }
      .am-md th,.am-md td { min-width:0!important; padding:7px 5px!important; font-size:15px!important; overflow-wrap:anywhere!important; }
      tr { break-inside:avoid; } thead { display:table-header-group; }
      .am-table-wrap { overflow:visible!important; }
      figure,.am-diagram { margin:12px 0!important; break-inside:avoid!important; max-width:100%!important; }
      .am-tree,.am-timeline { break-inside:avoid!important; }
      .am-tl-title { font-size:16px!important; line-height:1.5!important; }
      .am-tl-text { font-size:14px!important; line-height:1.6!important; }
      .am-tl-when { font-size:13px!important; }
      img { width:100%!important; max-height:420px!important; object-fit:contain!important; }
      .am-diagram svg { width:100%!important; max-width:100%!important; max-height:480px!important; height:auto!important; }
      figcaption { font-size:14px!important; line-height:1.6!important; }
      button { display:none!important; }
    }` });
    await page.pdf({
      path: pdf, printBackground: true, preferCSSPageSize: true, tagged: true, outline: true,
      displayHeaderFooter: true, headerTemplate: '<span></span>',
      footerTemplate: '<div style="font-family:Arial;font-size:9px;color:#596773;width:100%;text-align:center">2026-10-20 · <span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    });
    expect(errors).toEqual([]);
    expect(externalRequests).toEqual([]);
    const summary = { checkedAt: new Date().toISOString(), html: path.join(report, 'index.html'), pdf, checks, errors, externalRequests };
    fs.writeFileSync(path.join(qa, 'web-checks.json'), JSON.stringify(summary, null, 2));
    console.log(JSON.stringify(summary));
  } finally { await browser.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
