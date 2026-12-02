// Synthetic QA only: exercise the actual offline files and download mechanism.
const { chromium, expect } = require('../../apps/web/node_modules/@playwright/test');
const path = require('node:path');
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
const src = path.resolve('docs/设计方案/用户验收/Demo3-设计师独立判级-v1');
const out = path.resolve('outputs', 'demo3-designer-qa-' + Date.now());

(async () => {
  fs.mkdirSync(out);
  const browser = await chromium.launch({ channel: 'msedge' });
  const responses = [];
  try {
    let firstId;
    for (const seat of ['A', 'B']) {
      const page = await browser.newPage({ viewport: { width: seat === 'A' ? 390 : 1440, height: 900 } });
      const network = [];
      page.on('request', req => { if (/^https?:/.test(req.url())) network.push(req.url()); });
      await page.goto(pathToFileURL(path.join(src, '独立判级-' + seat + '.html')).href);
      await expect(page.locator('output')).toContainText('0 / 28');
      await expect(page.getByRole('combobox')).toHaveCount(56);
      if (seat === 'A') firstId = await page.locator('li').first().getAttribute('data-id');
      const row = page.locator('[data-id="' + firstId + '"]');
      await row.getByLabel('风险等级').selectOption('L4');
      await row.getByLabel('自主上限').selectOption(seat === 'A' ? 'AL2' : 'AL3');
      await expect(page.locator('output')).toContainText('1 / 28');
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      if (seat === 'A') await page.screenshot({ path: path.join(out, 'mobile.png') });
      const downloaded = page.waitForEvent('download');
      await page.getByRole('button', { name: '导出当前判断' }).click();
      const target = path.join(out, 'synthetic-' + seat + '.json');
      await (await downloaded).saveAs(target);
      responses.push(target);
      expect(network).toEqual([]);
      await page.close();
    }
  } finally { await browser.close(); }
  const run = require('node:child_process').spawnSync('uv', ['run', 'python', '-m',
    'scripts.experiments.demo3_designer_study', 'score', ...responses, path.join(out,'synthetic-comparison.json')], { encoding: 'utf8' });
  if (run.status !== 0) throw Error(run.stderr || run.error?.message || 'scoring failed');
  const { totals } = JSON.parse(fs.readFileSync(path.join(out,'synthetic-comparison.json'),'utf8'));
  expect(totals.risk.agree).toBe(1);
  expect(totals.joint.disagree).toBe(1);
  expect(totals.joint.unresolved).toBe(27);
  expect(totals.joint.meets_85_on_complete_pair).toBeNull();
  console.log(out, '2 offline downloads, no network requests, incomplete pair cannot pass');
})().catch(e => { console.error(e); process.exitCode=1; });
