const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve('outputs/swarm-stages-20261024/review');
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const errors = [], posts = [], checks = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1400 } });
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (r.method() === 'POST') posts.push(r.url()); });
    await page.goto('http://localhost:3010');
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    await page.getByRole('complementary', { name: '最近任务' }).getByRole('button', { name: /准备周度办公简报/ }).first().click();
    const nav = page.getByRole('navigation', { name: '工作区视图' });
    await nav.getByRole('button', { name: '任务', exact: true }).click();
    const graph = page.getByRole('region', { name: 'Agent 分工', exact: true });
    await expect(graph.locator('.unified-workers > article')).toHaveCount(5);
    await expect(graph.locator('.unified-worker-result[open]')).toHaveCount(0);
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: width === 390 ? 844 : 1400 });
      await graph.scrollIntoViewIfNeeded();
      await page.screenshot({ path: path.join(out, `stages-${width}.png`), fullPage: true });
      const second = page.getByRole('region', { name: '协作阶段 2', exact: true });
      await second.locator('.unified-worker-result > summary').first().click();
      await second.scrollIntoViewIfNeeded();
      await page.screenshot({ path: path.join(out, `review-result-${width}.png`), fullPage: true });
      checks.push({ width, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
      await second.locator('.unified-worker-result > summary').first().click();
    }
    await page.setViewportSize({ width: 1680, height: 1400 });
    await nav.getByRole('button', { name: '依据', exact: true }).click();
    await expect(page.locator('.unified-evidence-finding').first()).toBeVisible();
    await page.screenshot({ path: path.join(out, 'evidence.png'), fullPage: true });
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ errors, posts, checks }, null, 2));
    if (errors.length || posts.length || checks.some(c => c.overflow)) throw Error('Read-only visual review failed');
    console.log(JSON.stringify({ errors, posts, checks }));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
