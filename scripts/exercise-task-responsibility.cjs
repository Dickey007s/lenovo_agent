const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.argv[2] || 'outputs/task-responsibility-20261024');
fs.mkdirSync(out, { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const api = process.env.DEMO_API_URL || 'http://localhost:8010';
const web = process.env.DEMO_WEB_URL || 'http://localhost:3010';
(async () => {
  await require('./demo-service-preflight.cjs').checkDemoService(api);
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const errors = [], checks = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(web, { waitUntil: 'domcontentloaded' });
    for (const [name, title] of [['word', '整理 Word 招聘要求'], ['rule', '按明确例外整理权限'], ['missing', '有余额，不等于已收款'], ['judgment', '变更例外，先交负责人']]) {
      if (process.argv[3] && process.argv[3] !== name) continue;
      await page.locator('.unified-new').click();
      await page.getByRole('button', { name: 'Demo 1 · 单任务协作', exact: true }).click();
      await page.locator('.office-division-examples summary').click();
      await page.locator('.office-division-examples').getByRole('button', { name: new RegExp(title) }).click();
      await page.locator('.loop-contract-settings summary').click();
      await page.getByRole('spinbutton', { name: '最大轮次', exact: true }).fill('2');
      await page.getByRole('spinbutton', { name: '模型调用', exact: true }).fill('6');
      await page.screenshot({ path: path.join(out, `${name}-input.png`), fullPage: true });
      const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/v1/harness/runs'));
      await page.getByRole('button', { name: '启动 Control Loop', exact: true }).click();
      const id = (await (await response).json()).run.run_id;
      let run, version = -1, changed = Date.now(), singleSelected = false;
      const deadline = Date.now() + 600000;
      while (Date.now() < deadline) {
        run = await (await fetch(`${api}/v1/harness/runs/${encodeURIComponent(id)}`)).json();
        save(`${name}.json`, run);
        if (run.version !== version) { version = run.version; changed = Date.now(); }
        if (!singleSelected && run.status === 'waiting_input' && run.topology_admission?.user_confirmation_required && await page.getByRole('button', { name: '改回单 Controller', exact: true }).isVisible()) {
          await page.getByRole('button', { name: '改回单 Controller', exact: true }).click();
          singleSelected = true;
          changed = Date.now();
          continue;
        }
        if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 8000)) break;
        await wait(900);
      }
      if (!['completed', 'failed', 'stopped', 'waiting_input'].includes(run.status)) throw new Error(`Run did not settle: ${id}`);
      await page.reload({ waitUntil: 'domcontentloaded' });
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
      await page.getByRole('region', { name: '本次人机分工', exact: true }).waitFor();
      const division = await page.getByRole('region', { name: '本次人机分工', exact: true }).innerText();
      for (const width of [1680, 390]) {
        await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
        await page.locator('.unified-main-scroll').evaluate(el => el.scrollTo(0, 0));
        await page.screenshot({ path: path.join(out, `${name}-${width}.png`), fullPage: true });
        checks.push({ name, width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      }
      await page.setViewportSize({ width: 1680, height: 1080 });
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
      await page.screenshot({ path: path.join(out, `${name}-evidence.png`), fullPage: true });
      const summary = { name, title, run_id: id, status: run.status, calls: run.budget.model_calls_used, singleSelected, division, findingTitles: run.result?.findings.map(f => f.title) };
      save(`${name}-summary.json`, summary);
      console.log(JSON.stringify(summary));
    }
    save('browser-checks.json', { errors, checks });
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
