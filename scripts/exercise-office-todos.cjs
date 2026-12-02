const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.argv[2] || 'outputs/office-todos-20261024');
fs.mkdirSync(out, { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const base = `${process.env.DEMO_API_URL || 'http://localhost:8010'}/v1/harness`;
(async () => {
  await require('./demo-service-preflight.cjs').checkDemoService(new URL(base).origin);
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const errors = [], starts = [], checks = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('response', async response => {
      if (response.request().method() === 'POST' && response.url() === `${base}/runs` && response.ok()) {
        const run = (await response.json()).run;
        starts.push(run.run_id); save('starts.json', starts);
      }
    });
    await page.goto(process.env.DEMO_WEB_URL || 'http://localhost:3010', { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    for (const set of process.argv[3] ? process.argv[3].split(',').map(Number) : [0, 1]) {
      if (set) await page.locator('.unified-new').click();
      await page.getByLabel('待办示例', { exact: true }).selectOption(String(set));
      if (process.env.DEMO_INSTRUCTIONS_FILE) {
        const instructions = JSON.parse(fs.readFileSync(process.env.DEMO_INSTRUCTIONS_FILE, 'utf8'));
        for (const [index, instruction] of instructions.entries()) {
          await page.getByRole('region', { name: '多任务待办' }).locator('textarea').nth(index).fill(instruction);
        }
      }
      await page.screenshot({ path: path.join(out, `set-${set}-input.png`), fullPage: true });
      const startIndex = starts.length;
      await page.getByRole('button', { name: '开始全部待办', exact: true }).click();
      await expect(page.locator('.todo-receipt button')).toHaveCount(3, { timeout: 90000 });
      const ids = starts.slice(startIndex);
      if (ids.length !== 3) throw Error('Expected three independent accepted starts');
      const stable = new Map();
      const capturedStages = new Set();
      let settled = false;
      const deadline = Date.now() + 660000;
      while (Date.now() < deadline) {
        let finished = 0;
        for (const [index, id] of ids.entries()) {
          const run = await (await fetch(`${base}/runs/${encodeURIComponent(id)}`)).json();
          save(`set-${set}-task-${index + 1}.json`, run);
          if (stable.get(id)?.version !== run.version) stable.set(id, { version: run.version, time: Date.now() });
          if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - stable.get(id).time > 20000)) finished++;
          if (run.work_units?.some(unit => ['running', 'reserved'].includes(unit.state))) {
            await page.screenshot({ path: path.join(out, `set-${set}-running.png`), fullPage: true });
            const stage = run.work_units.some(unit => ['running', 'reserved'].includes(unit.state) && unit.depends_on.length) ? 'dependent' : 'root';
            if (index === 0 && !capturedStages.has(stage)) {
              capturedStages.add(stage);
              await page.getByRole('button', { name: '查看任务', exact: true }).nth(index).click();
              await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
              await page.getByRole('region', { name: 'Agent 分工', exact: true }).waitFor();
              await page.screenshot({ path: path.join(out, `set-${set}-${stage}-active.png`), fullPage: true });
              await page.getByRole('button', { name: '返回本次待办', exact: true }).click();
            }
          }
        }
        if (finished === 3) { settled = true; break; }
        await wait(2500);
      }
      if (!settled) throw Error(`Batch ${set} did not settle`);
      await page.getByRole('button', { name: '刷新任务', exact: true }).click();
      await expect(page.locator('.todo-receipt')).not.toContainText(['执行中', '执行中', '执行中'], { timeout: 15000 });
      await wait(3500);
      const before = starts.length;
      const content = await page.getByRole('region', { name: '多任务待办' }).innerText();
      save(`set-${set}-screen.json`, { content });
      for (const width of [1680, 390]) {
        await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
        await page.screenshot({ path: path.join(out, `set-${set}-${width}.png`), fullPage: true });
        checks.push({ set, width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      }
      await page.setViewportSize({ width: 1680, height: 1080 });
      for (let i = 0; i < 3; i++) {
        await page.getByRole('button', { name: '查看任务', exact: true }).nth(i).click();
        await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
        await page.getByRole('region', { name: 'Agent 分工', exact: true }).waitFor();
        await page.screenshot({ path: path.join(out, `set-${set}-task-${i + 1}-agents.png`), fullPage: true });
        await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '成果', exact: true }).click();
        await page.screenshot({ path: path.join(out, `set-${set}-task-${i + 1}-result.png`), fullPage: true });
        await page.getByRole('button', { name: '返回本次待办', exact: true }).click();
        await expect(page.getByRole('region', { name: '多任务待办' })).toBeVisible();
        await expect(page.getByRole('button', { name: '查看任务', exact: true })).toHaveCount(3);
      }
      checks.push({ set, readOnlyNavigation: starts.length === before });
      console.log(JSON.stringify({ set, ids, content }));
    }
    save('browser-checks.json', { errors, checks, starts });
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
