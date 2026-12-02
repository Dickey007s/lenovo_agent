const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');

const root = path.resolve(__dirname, '..');
const output = path.join(root, 'outputs/ui-refinement-20261022');
const report = path.join(root, 'docs/reports/ui-refinement-20261022/index.html');

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const results = [];
  try {
    for (const width of [1440, 390]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.goto(pathToFileURL(report).href);
      await expect(page.locator('img')).toHaveCount(4);
      await expect.poll(() => page.locator('img').evaluateAll(images => images.every(img => img.complete && img.naturalWidth > 0))).toBe(true);
      expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)).toBe(false);
      const links = await page.locator('a[href]').evaluateAll(anchors => anchors.map(anchor => anchor.href).filter(href => href.startsWith('file:')));
      for (const link of links) expect(fs.existsSync(require('node:url').fileURLToPath(link))).toBe(true);
      expect(errors).toEqual([]);
      await page.screenshot({ path: path.join(output, `report-${width}.png`) });
      results.push({ width, images: 4, overflow: false, errors, localLinks: links.length });
      await page.close();
    }
    const page = await browser.newPage();
    const posts = [];
    page.on('request', request => { if (request.method() === 'POST') posts.push(request.url()); });
    await page.goto('http://localhost:3000/');
    await expect(page.getByRole('heading', { name: '办公资料库', exact: true })).toBeVisible();
    await expect(page.getByRole('textbox', { name: '任务指令' })).toBeVisible();
    expect(posts).toEqual([]);
    results.push({ preview: 'http://localhost:3000/', scope: 'read-only empty task entry; memory API; no model calls', posts });
    fs.writeFileSync(path.join(output, 'report-checks.json'), JSON.stringify(results, null, 2));
    console.log(JSON.stringify(results, null, 2));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
