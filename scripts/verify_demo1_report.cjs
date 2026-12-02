const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
async function main() {
  const root = path.resolve('docs/reports/demo1-real-task-20261010');
  const output = path.resolve('outputs/demo1-clarity-20261010');
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const checks = [];
  try {
    for (const width of [1920, 390]) {
      const page = await browser.newPage({ viewport: { width, height: width === 1920 ? 1080 : 844 } });
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(pathToFileURL(path.join(root, 'index.html')).href);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      const assets = await page.locator('a[href]').evaluateAll(links => links.map(link => link.getAttribute('href')).filter(href => !href.startsWith('#') && !href.startsWith('http')));
      assets.forEach(asset => { if (!fs.existsSync(path.join(root, asset))) throw new Error(`Missing ${asset}`); });
      for (const video of await page.locator('video').all()) {
        await video.evaluate(async node => {
          if (node.closest('details')) node.closest('details').open = true;
          node.load(); node.muted = true; await node.play();
        });
        await expect.poll(() => video.evaluate(node => node.currentTime)).toBeGreaterThan(0.1);
        const metadata = await video.evaluate(node => ({ width: node.videoWidth, height: node.videoHeight, duration: node.duration }));
        expect(metadata.width).toBe(1920);
        checks.push({ viewportWidth: width, ...metadata, playback: true });
        await video.evaluate(node => node.pause());
      }
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow).toBeLessThanOrEqual(0);
      expect(errors).toEqual([]);
      await page.screenshot({ path: path.join(output, `report-${width}.png`) });
      await page.close();
    }
    fs.writeFileSync(path.join(root, 'report-checks.json'), JSON.stringify({ passed: true, checks }, null, 2));
    console.log(JSON.stringify({ passed: true, checks }));
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
