const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium } = require('../apps/web/node_modules/@playwright/test');
(async () => {
  const out = path.resolve('outputs/primary-design-20261026');
  const pages = [
    ['alignment', 'docs/reports/primary-design-alignment-20261026/index.html'],
    ['speaker', 'docs/presentations/copilot-unified-20261026/speaker-script-primary.html'],
  ];
  const browser = await chromium.launch({ channel: 'msedge' });
  const checks = [];
  try {
    for (const [name, file] of pages) {
      const page = await browser.newPage();
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(pathToFileURL(path.resolve(file)).href);
      await page.evaluate(() => Promise.all(Array.from(document.images).map(i => i.decode().catch(() => {}))));
      for (const width of [1440,390]) {
        await page.setViewportSize({ width, height:900 });
        const state = await page.evaluate(() => ({
          overflow: document.documentElement.scrollWidth > innerWidth,
          images: [...document.images].map(i => ({ loaded:i.complete && i.naturalWidth > 0, src:i.getAttribute('src').slice(0,120) })),
          links: [...document.querySelectorAll('a[href]')].map(a => a.href).filter(s => s.startsWith('file:')),
        }));
        const missing = state.links.filter(href => !fs.existsSync(fileURLToPath(href.split('#')[0])));
        checks.push({ name,width,overflow:state.overflow,images:state.images.length,brokenImages:state.images.filter(i => !i.loaded),missing,errors });
        await page.screenshot({ path:path.join(out, `${name}-${width}.png`), fullPage:true });
        await page.screenshot({ path:path.join(out, `${name}-${width}-viewport.png`) });
        if (state.overflow || missing.length || state.images.some(i => !i.loaded) || errors.length) throw Error(JSON.stringify(checks.at(-1)));
      }
      await page.close();
    }
  } finally {
    await browser.close();
    fs.writeFileSync(path.join(out,'artifact-checks.json'),JSON.stringify(checks,null,2));
  }
  console.log(JSON.stringify(checks));
})().catch(e => { console.error(e); process.exitCode=1; });
