const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.argv[2] || 'outputs/task-journey-20261024');
const parent = JSON.parse(fs.readFileSync(path.join(out, 'word.json'), 'utf8'));
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const posts = [], errors = [];
    page.on('request', request => { if (request.method() === 'POST') posts.push({ url: request.url(), body: request.postDataJSON() }); });
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://localhost:3010', { waitUntil: 'domcontentloaded' });
    await page.getByRole('complementary', { name: '最近任务' }).getByRole('button', { name: /整理 Word 招聘要求/ }).click();
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '成果', exact: true }).click();
    const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/continue'));
    await page.getByRole('button', { name: '确认并启动', exact: true }).first().click();
    const receipt = await response;
    const data = await receipt.json();
    save('followup-start.json', { status: receipt.status(), body: receipt.request().postDataJSON(), response: data });
    if (receipt.status() !== 202) throw Error(JSON.stringify(data));
    const child = data.run;
    if (child.task_id !== parent.task_id || child.parent_run_id !== parent.run_id) throw Error('Task lineage mismatch');
    let run, version = -1, changed = Date.now();
    const deadline = Date.now() + 600000;
    while (Date.now() < deadline) {
      run = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(child.run_id)}`)).json();
      save('followup.json', run);
      if (run.version !== version) { version = run.version; changed = Date.now(); }
      if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 8000)) break;
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
    const checks = [];
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
      await page.locator('.unified-main-scroll').evaluate(el => el.scrollTo(0, 0));
      await page.screenshot({ path: path.join(out, `followup-${width}.png`), fullPage: true });
      checks.push({ width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
    }
    await page.getByRole('navigation', { name: '切换任务分支' }).getByRole('button', { name: /初始处理/ }).click();
    await page.getByText('历史运行，只读查看。', { exact: false }).waitFor();
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '成果', exact: true }).click();
    const oldAfter = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(parent.run_id)}`)).json();
    const task = await (await fetch(`http://localhost:8010/v1/harness/tasks/${parent.task_id}`)).json();
    save('followup-checks.json', { posts, errors, checks, parentUnchanged: JSON.stringify(oldAfter) === JSON.stringify(parent), task });
    console.log(JSON.stringify({ child: child.run_id, task: child.task_id, status: run.status, calls: run.budget.model_calls_used, posts: posts.length, parentUnchanged: JSON.stringify(oldAfter) === JSON.stringify(parent), checks, errors }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
