const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const inspectOnly = process.argv.includes('--inspect-pending');
const input = path.resolve(`outputs/task-responsibility-20261024/${inspectOnly ? 'pending' : 'retest'}`);
const out = path.resolve(`outputs/task-responsibility-20261024/${inspectOnly ? 'pending/review' : 'final'}`);
fs.mkdirSync(out, { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
const readRun = async id => (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(id)}`)).json();
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const errors = [], posts = [], checks = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (r.method() === 'POST') posts.push({ url: r.url(), body: r.postDataJSON() }); });
    await page.goto('http://localhost:3010');
    for (const name of inspectOnly ? ['judgment'] : ['rule', 'missing', 'judgment']) {
      const summary = JSON.parse(fs.readFileSync(path.join(input, `${name}-summary.json`), 'utf8'));
      await page.getByRole('complementary', { name: '最近任务' }).getByRole('button', { name: new RegExp(summary.title) }).first().click();
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
      const division = page.getByRole('region', { name: '本次人机分工', exact: true });
      await expect(division.locator('[data-responsibility="analysis"]')).toHaveCount(1);
      await expect(division.locator('[data-responsibility="judgment"]')).toHaveCount(name === 'judgment' ? 1 : 0);
      await expect(division.locator('[data-responsibility="missing"]')).toHaveCount(name === 'missing' ? 1 : 0);
      save(`${name}.json`, await readRun(summary.run_id));
      save(`${name}-display.json`, { text: await division.innerText() });
      for (const width of [1680, 390]) {
        await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
        await page.locator('.unified-main-scroll').evaluate(el => el.scrollTo(0, 0));
        await page.screenshot({ path: path.join(out, `${name}-${width}.png`), fullPage: true });
        checks.push({ name, width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      }
      await page.setViewportSize({ width: 1680, height: 1080 });
    }
    await page.getByRole('button', { name: '查看问题与选项', exact: true }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog.getByRole('radio', { checked: true })).toHaveCount(0);
    await expect(dialog.getByRole('button', { name: '接受并交给 Agent', exact: true })).toBeDisabled();
    if (posts.length) throw new Error('Browsing unexpectedly issued a POST');
    await expect(dialog.locator('.file-preview')).toBeVisible();
    await page.screenshot({ path: path.join(out, 'judgment-source.png'), fullPage: true });
    await dialog.locator('.evidence-review-decision').scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(out, 'judgment-options.png'), fullPage: true });
    if (inspectOnly) {
      save('browser-checks.json', { errors, checks, posts, sourceLoaded: true, noPreselection: true });
      console.log('Pending judgment inspected with source loaded; no decision submitted.');
      return;
    }
    // Exercise one explicit, read-only human decision; this grants no external action.
    const parent = JSON.parse(fs.readFileSync(path.join(out, 'judgment.json'), 'utf8'));
    await dialog.getByRole('radio', { name: /维持现规则/ }).check();
    const childResponse = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/continue'));
    await dialog.getByRole('button', { name: '接受并交给 Agent', exact: true }).click();
    const child = (await (await childResponse).json()).run;
    expect(child.task_id).toBe(parent.task_id);
    expect(child.parent_run_id).toBe(parent.run_id);
    let final, version = -1, changed = Date.now();
    const deadline = Date.now() + 600000;
    while (Date.now() < deadline) {
      final = await readRun(child.run_id);
      if (version !== final.version) { version = final.version; changed = Date.now(); }
      if (['completed', 'failed', 'stopped'].includes(final.status) || (final.status === 'waiting_input' && Date.now() - changed > 8000)) break;
      await new Promise(resolve => setTimeout(resolve, 800));
    }
    save('handoff.json', final);
    save('parent-after-decision.json', await readRun(parent.run_id));
    save('browser-checks.json', { errors, checks, posts, beforeDecisionPosts: 0, sameTask: final.task_id === parent.task_id });
    await page.reload({ waitUntil: 'domcontentloaded' });
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
    await expect(page.getByRole('navigation', { name: '切换任务分支' }).getByRole('button')).toHaveCount(2);
    await page.screenshot({ path: path.join(out, 'handoff.png'), fullPage: true });
    console.log(JSON.stringify({ status: final.status, calls: final.budget.model_calls_used, task: final.task_id, parent: parent.run_id, child: final.run_id, errors, checks }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
