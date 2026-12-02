const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium } = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(process.argv[2]);
const files = fs.readdirSync(root, { recursive: true }).filter(name => name.endsWith('.html'));
async function main() {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage();
  page.setDefaultTimeout(15000);
  const errors = [], network = [], result = { pages: 0, localReferences: 0, comparisons: 0, videos: [], viewports: [], errors, network };
  page.on('pageerror', error => errors.push(error.message));
  await page.route(/^https?:/, route => { network.push(route.request().url()); return route.abort(); });
  try {
    for (const name of files) {
      console.log(`Checking ${name}`);
      await page.goto(pathToFileURL(path.join(root, name)).href);
      const refs = await page.locator('[href],[src],[poster]').evaluateAll(nodes => nodes.flatMap(node => ['href','src','poster'].filter(key => node.hasAttribute(key)).map(key => ({ raw: node.getAttribute(key), url: new URL(node.getAttribute(key), document.baseURI).href }))));
      for (const ref of refs) {
        if (!ref.url.startsWith('file:')) continue;
        const url = new URL(ref.url), file = fileURLToPath(url);
        const relative = path.relative(root, file);
        assert(!relative.startsWith('..') && !path.isAbsolute(relative), `Escaped package: ${ref.raw}`);
        assert(fs.existsSync(file), `Missing: ${ref.raw}`);
        if (url.hash && file === path.join(root, name)) assert(await page.locator(`[id="${decodeURIComponent(url.hash.slice(1))}"]`).count(), `Missing anchor: ${url.hash}`);
        result.localReferences++;
      }
      if (name.endsWith('index.html')) {
        await page.evaluate(() => document.querySelectorAll('img[src]').forEach(img => img.loading = 'eager'));
        for (const width of [1440, 390]) {
          await page.setViewportSize({ width, height: 960 });
          assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 2), `Overflow ${name} ${width}`);
          result.viewports.push({ name, width, passed: true });
        }
        for (const button of await page.locator('[data-stage],[data-compare],[data-flow],[data-evidence]').all()) {
          console.log(`Switch ${await button.textContent()}`);
          await button.click();
          assert.equal(await button.getAttribute('aria-pressed'), 'true');
          await page.evaluate(async () => Promise.all([...document.images].map(img => img.decode().catch(() => {}))));
          assert(await page.evaluate(() => [...document.images].filter(img => img.getAttribute('src')).every(img => img.complete && img.naturalWidth > 0)), `Broken image ${name}`);
          result.comparisons++;
        }
        for (const video of await page.locator('video').all()) {
          console.log(`Video ${await video.getAttribute('src')}`);
          const info = await video.evaluate(async el => {
            el.closest('details').open = true; el.muted = true;
            await Promise.race([el.play(), new Promise((_, reject) => setTimeout(() => reject(new Error('Video playback timeout')), 15000))]); await new Promise(resolve => setTimeout(resolve, 350));
            const info = { file: el.getAttribute('src'), duration: el.duration, played: el.currentTime > 0 }; el.pause(); return info;
          });
          assert(info.played && Number.isFinite(info.duration)); result.videos.push(info);
        }
      }
      result.pages++;
    }
    assert.deepEqual(errors, []); assert.deepEqual(network, []);
    console.log(JSON.stringify(result, null, 2));
  } finally { await browser.close(); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
