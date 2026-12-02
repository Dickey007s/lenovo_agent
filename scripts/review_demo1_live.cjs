// Read-only revisit of the real saved task; no model calls or control requests.
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
async function main() {
  const root = path.resolve(process.argv[2] || 'docs/reports/demo1-real-task-20261010');
  const run = JSON.parse(fs.readFileSync(path.join(root, 'snapshot.json'), 'utf8'));
  const browser = await chromium.launch({ channel: 'msedge', headless: false });
  const context = await browser.newContext({ viewport: { width: 1920, height: 1200 }, recordVideo: { dir: path.join(root, 'raw'), size: { width: 1920, height: 1200 } } });
  await context.addInitScript(id => sessionStorage.setItem('office-agent:forte-public-office:active-run', id), run.run_id);
  const page = await context.newPage();
  const mutations = [], errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('**/v1/**', async route => {
    if (!['GET', 'HEAD', 'OPTIONS'].includes(route.request().method())) {
      mutations.push(route.request().url());
      return route.abort('blockedbyclient');
    }
    return route.continue();
  });
  const shot = async name => {
    await page.screenshot({ path: path.join(root, 'stills', name + '.png') });
    await page.waitForTimeout(3000);
  };
  try {
    await page.goto('http://localhost:3000/');
    await expect(page.getByTestId('task-delivery-ledger')).toContainText('2 份成果文件已生成');
    await expect(page.locator('.workspace-context-toolbar')).not.toContainText('入职时间表');
    await shot('current');
    await page.getByRole('button', { name: /成果与建议/ }).click();
    await page.locator('.workspace-artifacts').scrollIntoViewIfNeeded();
    await shot('decision');
    await page.getByRole('button', { name: '下载成果', exact: true }).first().scrollIntoViewIfNeeded();
    await shot('downloads');
    const downloadEvent = page.waitForEvent('download');
    await page.getByRole('button', { name: '下载成果', exact: true }).first().click();
    const download = await downloadEvent;
    await download.saveAs(path.join(root, 'raw', download.suggestedFilename()));
    const sameBytes = fs.readFileSync(path.join(root, download.suggestedFilename())).equals(fs.readFileSync(path.join(root, 'raw', download.suggestedFilename())));
    expect(sameBytes).toBe(true);
    await page.getByRole('button', { name: 'Agent 路径' }).click();
    await page.getByText('本轮过程与材料 · 4 份来源', { exact: true }).click();
    await shot('sources');
    await page.setViewportSize({ width: 390, height: 844 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await shot('current-mobile');
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    expect(errors).toEqual([]);
    expect(mutations).toEqual([]);
    fs.writeFileSync(path.join(root, 'review-checks.json'), JSON.stringify({ passed: true, sameBytes, mutations, errors, overflow, runId: run.run_id, scope: 'Read-only result walkthrough after UI toolbar correction, not another execution' }, null, 2));
  } finally {
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(root, 'review.webm'));
    await video.delete();
    await browser.close();
  }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
