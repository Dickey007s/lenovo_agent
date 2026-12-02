const fs = require('node:fs');
const path = require('node:path');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const out = path.resolve('outputs/primary-design-20261026');
const api = 'http://localhost:8027/v1/harness';
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
(async () => {
  const response = await fetch(`${api}/runs`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
    instruction: '准备跨部门周会风险简报。结合入职物资权限软件分配、招聘岗位说明和财务往来明细，核对各自的适用条件、例外和证据限制，再形成跨部门行动建议。不要只摘录标题，逐项保留具体原文依据。只能分析资料，不开通权限、不作录用决定、不确认实际到账。',
    idempotency_key: 'primary-design-complex-20261026-1', output_preference: 'analysis_only', execution_policy: 'automatic_readonly',
    loop: { max_rounds: 3, max_files_per_round: 8, max_model_calls: 10, deadline_seconds: 600 },
  }) });
  if (!response.ok) throw Error(`${response.status}: ${await response.text()}`);
  const { run: initial } = await response.json();
  save('complex-start.json', initial);
  const deadline = Date.now() + 660000;
  let run, version, stableAt = Date.now();
  while (Date.now() < deadline) {
    run = await (await fetch(`${api}/runs/${encodeURIComponent(initial.run_id)}`)).json();
    save('complex-run.json', run);
    if (run.version !== version) { version = run.version; stableAt = Date.now(); }
    if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - stableAt > 20000)) break;
    await new Promise(resolve => setTimeout(resolve, 2000));
  }
  console.log(JSON.stringify({ id: run.run_id, status: run.status, approach: run.plan?.execution_approach,
    topology: run.topology_admission?.mode, units: run.plan?.units.length, workers: run.worker_runs?.length,
    calls: run.budget?.model_calls_used, reviews: run.adaptive_reviews }));
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://localhost:3027', { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    await page.locator('.unified-task-items').getByRole('button').filter({ hasText: '准备入职与招聘交接清单' }).click();
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
    const graph = page.getByRole('region', { name: 'Agent 分工', exact: true });
    await expect(graph).toContainText('统一处理 2 个工作项');
    await graph.getByText('查看分工依据', { exact: true }).click();
    await graph.getByText('任务与结果', { exact: true }).click();
    await expect(graph).toContainText('原文清单整理');
    await page.screenshot({ path: path.join(out, 'primary-aligned-desktop.png') });
    await page.setViewportSize({ width: 390, height: 844 });
    await page.screenshot({ path: path.join(out, 'primary-aligned-mobile.png'), fullPage: true });
    save('primary-browser.json', { errors, mobileOverflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
