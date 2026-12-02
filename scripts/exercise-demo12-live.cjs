const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.env.LIVE_OUTPUT || 'outputs/demo12-live-20261024');
fs.mkdirSync(out, { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const base = 'http://localhost:8010/v1/harness';
async function getRun(id) { return (await fetch(`${base}/runs/${encodeURIComponent(id)}`)).json(); }

(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 }, deviceScaleFactor: 1 });
    const errors = [];
    const starts = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('response', async response => {
      if (response.request().method() === 'POST' && response.url() === `${base}/runs` && response.ok()) {
        const body = await response.json();
        starts.push(body.run.run_id);
        save('submitted-runs.json', starts);
      }
    });
    await page.goto('http://localhost:3010', { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    await page.screenshot({ path: path.join(out, 'demo2-todos.png'), fullPage: true });
    await page.getByRole('button', { name: '开始全部待办', exact: true }).click();
    await page.waitForFunction(() => document.querySelectorAll('.todo-receipt button').length === 3, { timeout: 90000 });
    const deadline = Date.now() + 700000;
    const stable = new Map();
    while (Date.now() < deadline) {
      let settled = 0;
      for (let i = 0; i < starts.length; i++) {
        const run = await getRun(starts[i]);
        save(`demo2-task-${i + 1}.json`, run);
        const old = stable.get(run.run_id);
        if (!old || old.version !== run.version) stable.set(run.run_id, { version: run.version, time: Date.now() });
        if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - stable.get(run.run_id).time > 15000)) settled++;
        console.log(JSON.stringify({ task: i + 1, status: run.status, calls: run.budget.model_calls_used, mode: run.topology_admission?.mode, workers: run.worker_runs.length }));
      }
      await page.screenshot({ path: path.join(out, 'demo2-progress.png'), fullPage: true });
      if (starts.length === 3 && settled === 3) break;
      await wait(5000);
    }
    await page.getByRole('button', { name: '查看任务', exact: true }).last().click();
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
    await page.screenshot({ path: path.join(out, 'demo2-agents.png'), fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: path.join(out, 'demo2-mobile.png'), fullPage: true });
    save('browser-checks.json', { errors, mobileOverflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), starts });
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
