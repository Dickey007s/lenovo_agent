const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve('outputs/adaptive-swarm-20261024');
const out = path.join(root, 'review');
fs.mkdirSync(out, { recursive: true });
const rows = [];
for (const group of ['first', 'second', 'third', 'variants', 'final-variants', 'source-grounded']) {
  for (const file of fs.readdirSync(path.join(root, group)).filter(f => /task-\d+\.json$/.test(f))) {
    const run = JSON.parse(fs.readFileSync(path.join(root, group, file), 'utf8'));
    rows.push({ group, run_id: run.run_id, instruction: run.instruction, status: run.status,
      mode: run.topology_admission?.mode, calls: run.budget.model_calls_used,
      workerReceipts: run.worker_runs.length, adopted: run.worker_runs.filter(w => w.output_used).length,
      reviews: run.adaptive_reviews || [], findings: run.result?.findings.length || 0 });
  }
}
const totals = { runs: rows.length, calls: rows.reduce((n, r) => n + r.calls, 0),
  reviews: rows.flatMap(r => r.reviews).length,
  expanded: rows.flatMap(r => r.reviews).filter(r => r.status === 'expanded').length };
fs.writeFileSync(path.join(root, 'live-summary.json'), JSON.stringify({ totals, rows }, null, 2));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const errors = [], posts = [], checks = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (r.method() === 'POST') posts.push(r.url()); });
    await page.goto('http://localhost:3014');
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    await page.getByRole('complementary', { name: '最近任务' }).getByRole('button', { name: /整理招聘与入职准备差异/ }).first().click();
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
    const graph = page.getByRole('region', { name: 'Agent 分工', exact: true });
    await expect(graph.locator('article')).toHaveCount(3);
    await expect(graph.locator('.unified-worker-result[open]')).toHaveCount(0);
    await expect(graph.getByRole('region', { name: '执行调整' })).toContainText('本次未新增工作');
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
      if (width === 390) await graph.scrollIntoViewIfNeeded();
      await page.screenshot({ path: path.join(out, `graph-${width}.png`), fullPage: true });
      checks.push({ width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
    }
    await page.setViewportSize({ width: 1680, height: 1080 });
    await graph.getByText('查看结果', { exact: true }).first().click();
    await expect(graph.locator('.unified-worker-result[open]')).toHaveCount(1);
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
    await expect(page.locator('.unified-evidence-finding').first()).toBeVisible();
    await page.screenshot({ path: path.join(out, 'evidence.png'), fullPage: true });
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ totals, errors, posts, checks }, null, 2));
    if (errors.length || posts.length || checks.some(c => c.overflow)) throw Error('Read-only review failed');
    console.log(JSON.stringify({ totals, errors, posts, checks }));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
