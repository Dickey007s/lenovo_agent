const fs = require('node:fs');
const path = require('node:path');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(__dirname, '..');
const folder = path.join(root, 'docs/showcase/office-agent-20261024');
const run = require('../outputs/showcase-live-20261024/missing.json');
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1920, height: 1200 } });
    await page.goto('http://localhost:3014');
    await page.getByText('返回任务', { exact: true }).waitFor();
    const nav = page.getByRole('navigation', { name: '工作区视图' });
    await nav.getByRole('button', { name: '任务', exact: true }).click();
    const section = page.getByRole('region', { name: '本次人机分工', exact: true });
    await expect(section).toContainText('1,700,000');
    await expect(section).toContainText('银行到账回单');
    await page.screenshot({ path: path.join(folder, 'images/missing-3.png'), animations: 'disabled' });
    await nav.getByRole('button', { name: '依据', exact: true }).click();
    await expect(page.getByRole('region', { name: '任务依据' })).toBeVisible();
    await page.screenshot({ path: path.join(folder, 'images/missing-4.png'), animations: 'disabled' });
    const cases = require(path.join(folder, 'cases.js'));
    const item = cases.find(c => c.id === 'missing');
    item.outcome = '账面期初 150 万元、本期借方 20 万元、期末 170 万元均附表格依据。到账凭证缺失，实际收款仍不能判断。用了 2 次真实模型调用；运行完成不等于全部业务问题已解决。';
    item.steps[2] = ['账面已核对，到账仍缺证', '一边保留 1 项已采用分析，一边单列需要补充的到账凭证；不把余额当成已收款。'];
    fs.writeFileSync(path.join(folder, 'cases.js'), `const showcaseCases = ${JSON.stringify(cases, null, 2)};\nif (typeof module !== 'undefined') module.exports = showcaseCases; else window.showcaseCases = showcaseCases;\n`);
    fs.writeFileSync(path.join(folder, 'capture-missing.json'), JSON.stringify({ id: 'missing', capturedAt: new Date().toISOString(), appUrl: 'http://localhost:3014', viewport: { width: 1920, height: 1200 }, source: 'live-provider-api', runIds: [run.run_id], taskIds: [run.task_id], calls: 2, states: [{ runId: run.run_id, status: run.status, workers: 0 }], steps: 4, note: 'Second real attempt; first attempt retained in outputs/showcase-live-20261024/first-missing. Steps 1-2 captured during this run; steps 3-4 reopened read-only after settling.' }, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
