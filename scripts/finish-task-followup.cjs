const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve('outputs/task-journey-20261024/retest');
const before = JSON.parse(fs.readFileSync(path.join(out, 'followup.json'), 'utf8'));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    await page.goto('http://localhost:3010');
    await page.getByRole('complementary', { name: '最近任务' }).getByRole('button', { name: /整理 Word 招聘要求/ }).click();
    const current = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(before.run_id)}`)).json();
    if (current.status === 'waiting_input' && current.topology_admission?.user_confirmation_required) {
      await page.getByRole('button', { name: '改回单 Controller', exact: true }).click();
    }
    let run, version = -1, changed = Date.now();
    const deadline = Date.now() + 600000;
    while (Date.now() < deadline) {
      run = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(before.run_id)}`)).json();
      if (run.version !== version) { version = run.version; changed = Date.now(); }
      if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 8000)) break;
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
    fs.writeFileSync(path.join(out, 'followup-final.json'), JSON.stringify(run, null, 2));
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
      await page.locator('.unified-main-scroll').evaluate(el => el.scrollTo(0, 0));
      await page.screenshot({ path: path.join(out, `followup-final-${width}.png`), fullPage: true });
    }
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '成果', exact: true }).click();
    await page.setViewportSize({ width: 1680, height: 1080 });
    await page.screenshot({ path: path.join(out, 'followup-result.png'), fullPage: true });
    console.log(JSON.stringify({ run: run.run_id, status: run.status, calls: run.budget.model_calls_used, titles: run.result?.findings.map(f => f.title) }));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
