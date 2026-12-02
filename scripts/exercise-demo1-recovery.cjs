const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve('outputs/demo12-live-20261024/recovery');
fs.mkdirSync(out, { recursive: true });
const original = require('../outputs/demo12-live-20261024/demo1-final/missing.json');
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    await page.goto('http://localhost:3010');
    await page.getByRole('button').filter({ hasText: '请分别核对以下要求：' }).click();
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
    await page.getByRole('button', { name: '查看核对详情', exact: true }).first().click();
    await page.screenshot({ path: path.join(out, 'before.png'), fullPage: true });
    const receipt = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/controls'));
    await page.getByRole('button', { name: '让 Agent 重新查找依据', exact: true }).click();
    const response = await receipt;
    save('control.json', { status: response.status(), body: response.request().postDataJSON(), response: await response.json() });
    let run, lastVersion = -1, changed = Date.now();
    const deadline = Date.now() + 600000;
    while (Date.now() < deadline) {
      run = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(original.run_id)}`)).json();
      save('after.json', run);
      if (run.version !== lastVersion) { lastVersion = run.version; changed = Date.now(); }
      if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 8000)) break;
      await new Promise(resolve => setTimeout(resolve, 1500));
    }
    await page.screenshot({ path: path.join(out, 'after.png'), fullPage: true });
    console.log(JSON.stringify({ status: run.status, calls: run.budget.model_calls_used, branches: run.branches, round: run.rounds.at(-1) }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
