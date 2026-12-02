const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.argv[2] || 'outputs/task-journey-20261024');
fs.mkdirSync(out, { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto('http://localhost:3010', { waitUntil: 'domcontentloaded' });
    for (const [name, title] of [['word', '整理 Word 招聘要求'], ['excel', '核对 Excel 往来账'], ['onboarding', '准备新员工入职清单']]) {
      await page.locator('.unified-new').click();
      await page.getByRole('button', { name: 'Demo 1 · 单任务协作', exact: true }).click();
      await page.getByRole('button', { name: new RegExp(title) }).click();
      await page.screenshot({ path: path.join(out, `${name}-input.png`), fullPage: true });
      await page.locator('.loop-contract-settings summary').click();
      await page.getByRole('spinbutton', { name: '最大轮次', exact: true }).fill('2');
      await page.getByRole('spinbutton', { name: '模型调用', exact: true }).fill('6');
      const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/v1/harness/runs'));
      await page.getByRole('button', { name: '启动 Control Loop', exact: true }).click();
      const id = (await (await response).json()).run.run_id;
      let run, lastVersion = -1, changed = Date.now(), captured = false;
      const deadline = Date.now() + 600000;
      while (Date.now() < deadline) {
        run = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(id)}`)).json();
        save(`${name}.json`, run);
        if (run.version !== lastVersion) { lastVersion = run.version; changed = Date.now(); }
        if (run.rounds[0]?.plan && !captured) {
          await page.getByRole('region', { name: '首轮任务安排' }).getByText('处理安排', { exact: true }).waitFor();
          await page.screenshot({ path: path.join(out, `${name}-plan.png`), fullPage: true });
          captured = true;
        }
        if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 8000)) break;
        await wait(700);
      }
      await page.screenshot({ path: path.join(out, `${name}-task.png`), fullPage: true });
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
      await page.screenshot({ path: path.join(out, `${name}-evidence.png`), fullPage: true });
      console.log(JSON.stringify({ name, run_id: id, status: run.status, calls: run.budget.model_calls_used, follow_ups: run.result?.follow_ups }));
    }
    save('browser-checks.json', { errors, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
