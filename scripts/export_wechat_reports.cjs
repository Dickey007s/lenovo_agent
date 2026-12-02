const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium } = require('../apps/web/node_modules/@playwright/test');

const root = path.resolve(__dirname, '..');
const stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 15);
const out = process.argv[2] ? path.resolve(process.argv[2]) : path.join(root, 'outputs', `wechat-reports-${stamp}`);
const web = path.join(out, '网页报告');
const pdfDir = path.join(root, 'output', 'pdf');
const reports = [
  { key: 'copilot-cases-20261010', name: '人机共驾案例拆解', folder: '01-人机共驾案例拆解' },
  { key: 'september-progress-20261010', name: '九月以来工作进展汇报', folder: '02-工作进展汇报' },
];
const escape = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const shell = (title, body) => `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${escape(title)}</title><style>body{max-width:1000px;margin:40px auto;padding:0 24px;font:17px/1.85 "Microsoft YaHei",sans-serif;color:#20323b}h1{font-size:28px}a{color:#155dc3;overflow-wrap:anywhere}section{border-top:1px solid #ccd8df;padding:22px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:15px/1.9 "Microsoft YaHei",sans-serif}.note{color:#5a6871;font-size:15px}</style>${body}</html>`;

async function main() {
  fs.mkdirSync(web, { recursive: true });
  fs.mkdirSync(pdfDir, { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const externalRequests = [];
  await page.route(/^https?:/, route => { externalRequests.push(route.request().url()); return route.abort(); });
  const manifest = { createdAt: new Date().toISOString(), reports: [], externalRequests };
  try {
    for (const report of reports) {
      const source = path.join(root, 'docs', 'reports', report.key);
      const dest = path.join(web, report.folder);
      fs.mkdirSync(dest, { recursive: true });
      for (const name of ['index.html', 'report.css', 'report.js', 'assets', 'evidence', 'downloads', 'report-checks.json', 'README.md', 'BEFORE-AFTER.md', 'asset-sources.json']) {
        if (fs.existsSync(path.join(source, name))) fs.cpSync(path.join(source, name), path.join(dest, name), { recursive: true });
      }
      await page.goto(pathToFileURL(path.join(source, 'index.html')).href);
      const localDocs = await page.locator('a[href]').evaluateAll(links => links.map(link => ({ href: link.getAttribute('href'), url: link.href })).filter(link => link.href.startsWith('../')));
      const rewrites = {};
      for (const [index, link] of localDocs.entries()) {
        const original = fileURLToPath(new URL(link.url));
        if (!fs.existsSync(original)) throw new Error(`Missing reference: ${original}`);
        if (!/\.(md|json|txt)$/i.test(original)) throw new Error(`Unexpected supporting file: ${original}`);
        const target = `references/${index + 1}-${path.parse(original).name}.html`;
        fs.mkdirSync(path.join(dest, 'references'), { recursive: true });
        const title = path.basename(original);
        const archiveNote = original.includes('office-agent-archives') ? '<p class="note">此文件是原作者本机存档的说明快照。源代码备份不在本分享包内；文中本机路径不适用于接收者。</p>' : '';
        fs.writeFileSync(path.join(dest, target), shell(title, `<a href="../index.html">返回报告</a><h1>${escape(title)}</h1><p class="note">附带原始记录的文字快照。文中路径与 Markdown 链接用于追溯，不作为本包的导航入口。</p>${archiveNote}<pre>${escape(fs.readFileSync(original, 'utf8'))}</pre>`));
        rewrites[link.href] = target;
      }
      await page.evaluate(rewrites => {
        document.querySelectorAll('a[href]').forEach(link => { if (rewrites[link.getAttribute('href')]) link.setAttribute('href', rewrites[link.getAttribute('href')]); });
        const home = document.createElement('a');
        home.href = '../打开报告.html'; home.textContent = '返回两份报告目录';
        home.style.cssText = 'display:block;margin:12px 5%;font-size:14px';
        document.body.prepend(home);
      }, rewrites);
      fs.writeFileSync(path.join(dest, 'index.html'), '<!doctype html>\n' + await page.locator('html').evaluate(el => el.outerHTML));
      await page.goto(pathToFileURL(path.join(dest, 'index.html')).href);
      // Expand interactive content only for the PDF; the portable HTML keeps its original behavior.
      await page.evaluate(() => document.querySelectorAll('details').forEach(el => { el.open = true; }));
      if (report.key.startsWith('september')) {
        const states = [];
        for (const key of ['exact', 'ambiguous', 'missing']) {
          await page.locator(`[data-evidence="${key}"]`).click();
          states.push(await page.locator('#evidence-state').evaluate(el => el.outerHTML));
        }
        await page.evaluate(states => { document.querySelector('#evidence-state').outerHTML = states.join(''); }, states);
        await page.evaluate(() => {
          const section = document.createElement('section'); section.className = 'section';
          section.innerHTML = '<h2>补充图示与界面对照</h2><p>以下为网页切换项的静态展开。受控截图、真实回看与合同示意不能混作同条件效果实验。</p>';
          for (const [name, label] of [['before','9 月 22 日减法前：受控 UI 截图'],['after','9 月 22 日减法后：同一受控 UI 场景'],['current','10 月 10 日真实任务回看：不同于上述受控任务'],['calm','10 月 10 日继续精简：同一上线任务只读回看，未重新调用模型'],['swarm','Demo2 合同示意：不是一次真实五包完成记录']]) {
            const figure = document.createElement('figure'); figure.innerHTML = `<h3>${label}</h3><img src="assets/${name}.png" alt="${label}">`; section.append(figure);
          }
          document.body.append(section);
        });
      } else {
        await page.evaluate(() => {
          document.querySelectorAll('.screens').forEach(panel => {
            const figure = document.createElement('figure'); figure.className = 'pdf-before';
            figure.innerHTML = `<h3>修改前 / ${panel.dataset.case.toUpperCase()}</h3><img src="assets/${panel.dataset.case}-before.png" alt="修改前截图">`;
            panel.before(figure);
          });
        });
      }
      await page.evaluate(() => {
        document.querySelectorAll('video').forEach(video => {
          const note = document.createElement('p'); note.textContent = '本段为录屏。PDF 不播放视频，请在完整网页包中观看。'; video.replaceWith(note);
        });
        const note = document.createElement('p'); note.className = 'pdf-note';
        note.textContent = '微信阅读版 · 2026-10-10 · 已展开案例详情；录屏、交互和可下载成果请使用完整网页包。研究与验证边界沿用原报告。';
        document.body.prepend(note);
        document.querySelectorAll('img').forEach(img => img.loading = 'eager');
        document.querySelectorAll('a[href]').forEach(link => { if (link.href.startsWith('file:')) link.removeAttribute('href'); });
      });
      await page.addStyleTag({ content: `@media print {
        @page { size: 270mm 382mm; margin: 12mm; }
        body { font-size:15px!important; line-height:1.75!important; }
        h1 { font-size:32px!important; } h2 { font-size:25px!important; } h3 { font-size:18px!important; }
        header,main,footer { max-width:none; } main { padding:0!important; }
        body>header { padding:20px 0!important; } body>footer { display:none; }
        nav,.top,.switch,.segmented,button,.full,.speaker,dialog { display:none!important; }
        .section,section { padding:25px 0!important; break-before:auto!important; }
        .section:not(:first-child),main>section:not(:first-child) { break-before:page!important; }
        details,.video-block { display:block!important; } details { break-inside:auto; }
        summary { min-height:0!important; } summary::after { display:none!important; }
        h2,h3,summary { break-after:avoid; } p,li { orphans:3; widows:3; }
        figure,.screens,.pdf-before { break-inside:avoid; margin:18px 0!important; }
        img,.screen-scroll img { width:100%; height:auto; max-height:850px; object-fit:contain; }
        .screen-scroll { max-height:none!important; overflow:visible!important; border:0; }
        .screen-caption { min-height:0; } .change-case>summary { min-height:0; padding:12px 0; }
        .flow { grid-template-columns:repeat(${report.key.startsWith('copilot') ? 4 : 5},minmax(0,1fr)); gap:18px; }
        .capture-chain { grid-template-columns:repeat(5,minmax(0,1fr)); gap:15px; }
        .analysis,.change-columns,.proof-split { grid-template-columns:repeat(2,minmax(0,1fr)); gap:22px; }
        .three-cols,.summary,.finance,.swarm-steps { grid-template-columns:repeat(3,minmax(0,1fr)); gap:20px; }
        .timeline article,.wave { break-inside:avoid; }
        .change-case { break-inside:avoid; }
        .mechanism-state { min-height:0!important; margin:16px 0; break-inside:avoid; }
        .pdf-note { font-size:13px; color:#586879; border-bottom:1px solid #ccd8df; padding-bottom:12px; }
        .links { font-size:13px; } .table-wrap { overflow:visible; } table { min-width:0; }
        ${report.key.startsWith('copilot') ? 'details { break-inside:avoid; }' : ''}
      }` });
      await page.evaluate(async () => { await document.fonts.ready; await Promise.all(Array.from(document.images).map(img => img.decode().catch(() => {}))); });
      const pdf = path.join(pdfDir, `${report.name}-微信阅读版-20261010.pdf`);
      await page.pdf({ path: pdf, printBackground: true, preferCSSPageSize: true, displayHeaderFooter: true, headerTemplate: '<span></span>', footerTemplate: '<div style="font-size:9px;color:#667;width:100%;text-align:center"><span class="pageNumber"></span> / <span class="totalPages"></span></div>', margin: { bottom: '12mm' } });
      fs.copyFileSync(pdf, path.join(out, path.basename(pdf)));
      manifest.reports.push({ title: report.name, folder: report.folder, pdf, supportingDocuments: localDocs.length });
    }
    fs.writeFileSync(path.join(web, '打开报告.html'), shell('Office Agent - 两份汇报', `<h1>Office Agent · 两份汇报</h1><p>2026 年 10 月 10 日内容快照</p>${reports.map(r => `<section><h2><a href="${r.folder}/index.html">${r.name}</a></h2><p>${r.key.startsWith('copilot') ? '三个办公案例：什么时候让人介入，交接时展示什么，以及已有设计如何调整。' : '九月以来的工作、系统流程、证据捕获、多 Agent 协作、实际交付与改善前后。'}</p></section>`).join('')}<section><h2>阅读说明</h2><p>电脑：先将压缩包全部解压，再用 Edge 或 Chrome 打开本页。不要只转发某一个 index.html 文件。</p><p>截图、录屏、附件与支持材料在包内；论文等外部链接需要联网。这里是离线汇报，不是可运行的办公 Agent 服务。</p><p>手机优先阅读同时提供的两份 PDF。PDF 不包含视频播放和交互按钮；完整内容以网页包为准。</p><p class="note">未附带项目源码、数据库、密钥或本机运行服务。原始记录中本机路径仅用于追溯，不是接收者需要配置的路径。</p></section>`));
    fs.writeFileSync(path.join(out, '发送说明.txt'), '手机阅读：发送两份 PDF。\r\n电脑完整阅读：发送网页报告 ZIP，收件人全部解压后，用 Edge/Chrome 打开“打开报告.html”。\r\n不要只发送原 index.html，也不要发送 file:/// 本机链接。\r\nPDF 不播放录屏；网页包保留录屏、切换图片、成果文件和支持材料。\r\n此包不包含正在运行的 Agent 系统、源码、数据库或密钥。\r\n');
    fs.writeFileSync(path.join(out, 'export-manifest.json'), JSON.stringify(manifest, null, 2));
    console.log(JSON.stringify({ out, web, reports: manifest.reports, externalRequests }, null, 2));
  } finally { await browser.close(); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
