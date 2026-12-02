const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(__dirname, '../docs/deliverables/copilot-20261019');
const out = path.resolve(__dirname, '../outputs/principles-20261020/report-qa');
async function main() {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage();
    const errors = [], requests = [], checks = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route(/^https?:/, route => { requests.push(route.request().url()); return route.abort(); });
    for (const name of ['index.html', '03-principle-coverage.html', '08-principles-implementation.html']) {
      for (const width of [1440, 390]) {
        await page.setViewportSize({ width, height: 1000 });
        await page.goto(pathToFileURL(path.join(root, name)).href);
        await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(img => img.decode())); });
        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
        const links = await page.locator('a[href]').evaluateAll(nodes => nodes.map(n => n.href).filter(h => h.startsWith('file:')));
        for (const link of links) expect(fs.existsSync(fileURLToPath(new URL(link)))).toBe(true);
        await page.screenshot({ path: path.join(out, `${name}-${width}.png`), fullPage: true });
        checks.push({ name, width, links: links.length, images: await page.locator('img').count() });
      }
    }
    expect(errors).toEqual([]); expect(requests).toEqual([]);
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ checks, errors, requests }, null, 2));
    console.log(JSON.stringify({ pages: 3, viewportChecks: checks.length, errors, requests }));
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
