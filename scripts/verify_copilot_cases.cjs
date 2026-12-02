const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const folder = path.resolve(__dirname, '../docs/reports/copilot-cases-20261010');
const out = path.resolve(__dirname, '../outputs/copilot-cases-20261010/report');
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const results = [];
  try {
    for (const width of [1600, 1280, 390]) {
      const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 1100 } });
      const errors = [], requests = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('request', request => { if (/^https?:/.test(request.url())) requests.push(request.url()); });
      await page.goto(pathToFileURL(path.join(folder, 'index.html')).href);
      for (const link of await page.locator('[href]').evaluateAll(nodes => nodes.map(node => node.getAttribute('href')))) {
        if (/^https?:/.test(link)) continue;
        if (link.startsWith('#')) expect(await page.locator(link).count()).toBe(1);
        else expect(fs.existsSync(path.resolve(folder, decodeURIComponent(link.split('#')[0]))), link).toBe(true);
      }
      for (const panel of await page.locator('.screens').all()) {
        for (const stage of ['before', 'after']) {
          await panel.locator(`[data-stage="${stage}"]`).click();
          await expect(panel.locator(`[data-stage="${stage}"]`)).toHaveAttribute('aria-pressed', 'true');
          const size = await panel.locator('img').evaluate(async img => { await img.decode(); return [img.naturalWidth, img.naturalHeight]; });
          expect(size[0]).toBe(1600);
          expect(size[1]).toBeGreaterThanOrEqual(1400);
          expect(await panel.locator('.full').getAttribute('href')).toBe(await panel.locator('img').getAttribute('src'));
        }
      }
      for (const details of await page.locator('details').all()) {
        await details.locator('summary').focus();
        await page.keyboard.press('Enter');
        await expect(details).toHaveAttribute('open', '');
        await page.keyboard.press('Enter');
        await expect(details).not.toHaveAttribute('open', '');
      }
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      expect(overflow).toBeLessThanOrEqual(0);
      expect(errors).toEqual([]);
      expect(requests).toEqual([]);
      await page.evaluate(() => scrollTo(0, 0));
      await page.screenshot({ path: path.join(out, `overview-${width}.png`) });
      await page.locator('#c02').scrollIntoViewIfNeeded();
      await page.screenshot({ path: path.join(out, `case-${width}.png`) });
      results.push({ width, overflow, errors, networkRequests: requests.length, passed: true });
      await page.close();
    }
    fs.writeFileSync(path.join(folder, 'report-checks.json'), JSON.stringify({ date: new Date().toISOString(), results }, null, 2));
    console.log(JSON.stringify(results));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
