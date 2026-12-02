const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

// Inspect existing runs only. Never submit a task, approval or model request.
(async () => {
  const target = process.argv[2] || process.env.INSPECT_URL || 'http://localhost:3000/';
  const out = path.resolve(process.argv[3] || `outputs/blurt-feedback-20261025/live-${new URL(target).port}`);
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge' });
  const page = await browser.newPage({ viewport: { width: 1680, height: 1050 } });
  const errors = [], posts = [], apis = new Set(), runIds = new Set();
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (request.method() === 'POST') posts.push(request.url());
    if (request.url().includes('/v1/harness')) apis.add(new URL(request.url()).origin);
    const match = new URL(request.url()).pathname.match(/^\/v1\/harness\/runs\/([^/]+)$/);
    if (match) runIds.add(decodeURIComponent(match[1]));
  });
  try {
    const listing = page.waitForResponse(response => new URL(response.url()).pathname === '/v1/harness/runs' && response.request().method() === 'GET');
    await page.goto(target);
    await listing;
    await expect(page.getByRole('navigation', { name: '工作区视图' })).toBeVisible({ timeout: 20000 });
    await page.screenshot({ path: path.join(out, 'current.png') });
    const tasks = page.locator('.unified-task-items > button');
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    const count = Math.min(await tasks.count(), 4);
    for (let index = 0; index < count; index++) {
      await tasks.nth(index).click();
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
      const inspect = page.getByRole('button', { name: '核对这条依据', exact: true });
      await expect(inspect.first()).toBeVisible({ timeout: 15000 });
      if (await inspect.count()) {
        await inspect.first().click();
        await expect(page.getByRole('dialog').locator('.file-preview')).toBeVisible();
        await expect(page.getByRole('dialog').locator('.file-preview-loading')).toHaveCount(0);
        await page.screenshot({ path: path.join(out, `source-${index}.png`) });
        await page.keyboard.press('Escape');
      }
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '任务', exact: true }).click();
      await page.screenshot({ path: path.join(out, `task-${index}.png`) });
    }
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: 1000 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.screenshot({ path: path.join(out, `viewport-${width}.png`) });
    }
    expect(posts).toEqual([]);
    expect(errors).toEqual([]);
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ url: page.url(), apis: [...apis], runIds: [...runIds], tasksVisited: count, posts, errors }, null, 2));
    console.log(JSON.stringify({ tasksVisited: count, apis: [...apis], posts: posts.length, errors }));
  } catch (error) {
    await page.screenshot({ path: path.join(out, 'inspection-error.png') });
    console.log(JSON.stringify({ errors, apis: [...apis], text: (await page.locator('body').innerText()).slice(0, 1500) }));
    throw error;
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
