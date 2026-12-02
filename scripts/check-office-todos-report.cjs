const { chromium } = require('../apps/web/node_modules/@playwright/test');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const fs = require('node:fs');
const report = process.argv[2] || 'docs/reports/office-todos-20261024/index.html';
const out = process.argv[3] || 'outputs/office-todos-20261024';
const expectedImages = Number(process.argv[4] || 3);
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const checks = [], errors = [];
  try {
    const page = await browser.newPage();
    page.on('pageerror', e => errors.push(e.message));
    for (const width of [1680, 390]) {
      await page.setViewportSize({ width, height: 1000 });
      await page.goto(pathToFileURL(path.resolve(report)).href);
      await page.evaluate(() => Promise.all([...document.images].map(img => img.decode())));
      checks.push(await page.evaluate(() => ({ width: innerWidth, overflow: document.documentElement.scrollWidth > innerWidth,
        images: [...document.images].map(img => ({ loaded: img.complete && img.naturalWidth > 0, embedded: img.src.startsWith('data:') })) })));
      await page.screenshot({ path: path.join(out, `report-${width}.png`) });
    }
    fs.writeFileSync(path.join(out, 'report-checks.json'), JSON.stringify({ checks, errors }, null, 2));
    if (errors.length || checks.some(c => c.overflow || c.images.length !== expectedImages || c.images.some(img => !img.loaded || !img.embedded))) throw Error('Report validation failed');
    console.log(JSON.stringify({ checks, errors }));
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
