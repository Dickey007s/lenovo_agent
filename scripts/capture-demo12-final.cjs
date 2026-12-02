const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve('outputs/demo12-live-20261024/current-captures');
fs.mkdirSync(out, { recursive: true });
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const checks = [];
  try {
    for (const [name, source, tab] of [
      ['demo1-rule', 'outputs/demo12-live-20261024/demo1-final/rule.json', '依据'],
      ['demo1-interruption', 'outputs/demo12-live-20261024/recovery/after.json', '依据'],
      ['demo1-comparison', 'outputs/demo12-live-20261024/demo1-final/search.json', '依据'],
      ['demo2-team', 'outputs/demo12-live-20261024/final-run/demo2-task-3.json', '任务'],
    ]) {
      const run = read(source);
      const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.goto('http://localhost:3010', { waitUntil: 'domcontentloaded' });
      if (name === 'demo2-team') await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
      await page.getByRole('button').filter({ hasText: run.instruction.slice(0, 20) }).click();
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: tab, exact: true }).click();
      if (tab === '依据') await page.locator('.unified-evidence-finding blockquote').first().waitFor();
      else await page.getByRole('region', { name: 'Agent 分工' }).waitFor();
      if (name === 'demo1-interruption') {
        for (const label of ['有疑问的引用', '中断原因']) {
          const disclosure = page.getByText(label, { exact: true });
          if (await disclosure.count()) await disclosure.first().click();
        }
      }
      await page.screenshot({ path: path.join(out, `${name}.png`), fullPage: true });
      for (const width of [1680, 390]) {
        await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
        checks.push({ name, width, overflow, errors: [...errors] });
        if (width === 390) await page.screenshot({ path: path.join(out, `${name}-mobile.png`), fullPage: true });
      }
      await page.close();
    }
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify(checks, null, 2));
    console.log(JSON.stringify(checks));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
