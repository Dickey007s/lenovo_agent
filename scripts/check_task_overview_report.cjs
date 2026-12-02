const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');

const root = path.resolve(__dirname, '..');
const report = path.join(root, 'docs/reports/task-overview-20261022/index.html');
const output = path.join(root, 'outputs/task-overview-20261022');

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const checks = [];
  try {
    for (const width of [1440, 390]) {
      const page = await browser.newPage({ viewport: { width, height: 960 } });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.goto(pathToFileURL(report).href);
      await expect(page.locator('img')).toHaveCount(2);
      await expect.poll(() => page.locator('img').evaluateAll(images => images.every(image => image.complete && image.naturalWidth > 0))).toBe(true);
      expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
      const links = await page.locator('a[href]').evaluateAll(anchors => anchors.map(anchor => anchor.href).filter(href => href.startsWith('file:')));
      for (const link of links) expect(fs.existsSync(fileURLToPath(link))).toBe(true);
      expect(errors).toEqual([]);
      await page.screenshot({ path: path.join(output, `report-${width}.png`) });
      checks.push({ width, images: 2, overflow: false, errors, localLinks: links.length });
      await page.close();
    }
    const page = await browser.newPage();
    const posts = [];
    page.on('request', request => { if (request.method() === 'POST') posts.push(request.url()); });
    await page.goto('http://localhost:3000/');
    await expect(page.getByRole('heading', { name: '办公资料库', exact: true })).toBeVisible();
    await expect(page.getByRole('textbox', { name: '任务指令' })).toBeVisible();
    expect(posts).toEqual([]);
    checks.push({ preview: 'http://localhost:3000/', posts, scope: 'empty task entry only' });
    fs.writeFileSync(path.join(output, 'report-checks.json'), JSON.stringify(checks, null, 2));
    console.log(JSON.stringify(checks, null, 2));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
