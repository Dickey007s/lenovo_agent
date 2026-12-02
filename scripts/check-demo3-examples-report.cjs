const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium } = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(__dirname, '..');
(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const results = [];
    const report = pathToFileURL(path.join(root, 'docs/reports/demo3-examples-20261026/index.html')).href;
    for (const width of [1440, 390]) {
      await page.setViewportSize({ width, height: 1000 });
      await page.goto(report);
      await page.locator('img').evaluateAll(images => Promise.all(images.map(im => im.decode())));
      const facts = await page.evaluate(() => ({
        overflow: document.documentElement.scrollWidth > innerWidth,
        brokenImages: [...document.images].filter(im => !im.naturalWidth).length,
        headings: [...document.querySelectorAll('h3')].map(el => el.textContent),
        links: [...document.querySelectorAll('a[href]')].map(el => el.href),
      }));
      if (facts.overflow || facts.brokenImages) throw Error(JSON.stringify(facts));
      for (const link of facts.links) {
        if (link.startsWith('file:') && !fs.existsSync(fileURLToPath(link))) throw Error(`Missing file ${link}`);
      }
      results.push({ width, overflow: facts.overflow, brokenImages: facts.brokenImages });
      await page.screenshot({ path: path.join(root, `outputs/demo3-examples-20261026/report-${width}.png`), fullPage: true });
    }
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('http://localhost:3028/');
    await page.getByRole('button', { name: 'Demo 3 · 人机共驾', exact: true }).click();
    const section = page.getByRole('region', { name: '单步事项' });
    await section.locator('.office-action-examples > summary').click();
    await section.getByLabel('选择演示案例').selectOption('outbound-review');
    await section.getByRole('button', { name: '开始办理', exact: true }).click();
    await section.getByRole('button', { name: '确认登记测试发件' }).waitFor();
    if (!(await section.getByRole('button', { name: '确认登记测试发件' }).isDisabled())) throw Error('Confirmation must start disabled');
    await page.screenshot({ path: path.join(root, 'outputs/demo3-examples-20261026/preview-confirmation.png'), fullPage: true });
    await section.getByRole('button', { name: '稍后处理', exact: true }).click();
    await section.getByRole('button', { name: '办理另一件事项' }).click();
    await section.locator('.office-action-examples > summary').click();
    await section.getByLabel('选择演示案例').selectOption('conflicting-deadline');
    await page.screenshot({ path: path.join(root, 'outputs/demo3-examples-20261026/preview-ready.png'), fullPage: true });
    if (errors.length) throw Error(errors.join('\n'));
    fs.writeFileSync(path.join(root, 'outputs/demo3-examples-20261026/report-check.json'), JSON.stringify({ results, errors, preview: '3028 strong confirmation and new draft verified' }, null, 2));
    console.log('HTML desktop/mobile links and images valid; running preview verified.');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
