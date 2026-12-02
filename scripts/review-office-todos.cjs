const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve('outputs/office-todos-20261024/review');
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const errors = [], posts = [], checks = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (r.method() === 'POST') posts.push(r.url()); });
    await page.goto('http://localhost:3010');
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    for (const [name, title] of [['single', '整理招聘要求'], ['swarm', '准备入职与招聘交接清单'], ['sequential', '准备两个岗位的招聘要点']]) {
      await page.getByRole('complementary', { name: '最近任务' }).getByRole('button', { name: new RegExp(title) }).first().click();
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
      const graph = page.getByRole('region', { name: 'Agent 分工' });
      await expect(graph).toBeVisible();
      await graph.locator('summary').click();
      for (const width of [1680, 390]) {
        await page.setViewportSize({ width, height: width === 390 ? 844 : 1080 });
        await graph.scrollIntoViewIfNeeded();
        await page.screenshot({ path: path.join(out, `${name}-${width}.png`), fullPage: true });
        checks.push({ name, width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      }
      await page.setViewportSize({ width: 1680, height: 1080 });
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
      await expect(page.locator('.unified-evidence-finding').first()).toBeVisible();
      await page.screenshot({ path: path.join(out, `${name}-evidence.png`), fullPage: true });
    }
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ errors, posts, checks }, null, 2));
    if (errors.length || posts.length || checks.some(c => c.overflow)) throw Error('Read-only review failed');
    console.log(JSON.stringify({ errors, posts, checks }));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
