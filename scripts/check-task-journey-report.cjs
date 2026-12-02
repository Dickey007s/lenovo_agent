const { chromium } = require('../apps/web/node_modules/@playwright/test');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const fs = require('node:fs');
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const checks = [], errors = [];
  try {
    const page = await browser.newPage();
    page.on('pageerror', e => errors.push(e.message));
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: 1000 });
      await page.goto(pathToFileURL(path.resolve('docs/reports/task-journey-20261024/index.html')).href);
      const metrics = await page.evaluate(() => ({ overflow: document.documentElement.scrollWidth > innerWidth,
        images: [...document.images].map(img => ({ loaded: img.complete && img.naturalWidth > 0, embedded: img.src.startsWith('data:') })) }));
      checks.push({ width, ...metrics });
      await page.screenshot({ path: `outputs/task-journey-20261024/report-${width}.png`, fullPage: true });
    }
    fs.writeFileSync('outputs/task-journey-20261024/report-checks.json', JSON.stringify({ checks, errors }, null, 2));
    if (errors.length || checks.some(c => c.overflow || c.images.some(img => !img.loaded || !img.embedded))) throw Error(JSON.stringify({ checks, errors }));
    console.log(JSON.stringify({ checks, errors }));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
