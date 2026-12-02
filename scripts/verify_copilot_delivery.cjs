const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL, fileURLToPath } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(__dirname, '../docs/deliverables/copilot-20261019');
const quick = process.argv.includes('--quick');
const videoOnly = process.argv.includes('--video-only');
const output = path.resolve(__dirname, videoOnly ? '../outputs/copilot-delivery-20261020/60s-qa' : `../outputs/copilot-delivery-20261019/${quick ? 'quick-qa' : 'qa'}`);

async function main() {
  fs.mkdirSync(output, { recursive: true });
  fs.mkdirSync(path.join(root, 'pdf'), { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await browser.newPage();
  const errors = [], network = [], results = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route(/^https?:/, route => { network.push(route.request().url()); return route.abort(); });
  try {
    const files = videoOnly ? ['index.html'] : quick ? ['index.html', '07-before-after.html'] : ['index.html', ...fs.readdirSync(root).filter(n => /^0[1-7]-.*\.html$/.test(n))];
    for (const file of files) {
      for (const width of [1440, 390]) {
        await page.setViewportSize({ width, height: width === 390 ? 844 : 1000 });
        await page.goto(pathToFileURL(path.join(root, file)).href);
        await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(img => img.decode())); });
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        expect(overflow, `${file} ${width}px overflow`).toBeLessThanOrEqual(1);
        await page.screenshot({ path: path.join(output, `${file}-${width}.png`), fullPage: true });
        results.push({ file, width, overflow, images: await page.locator('img').count() });
      }
      if (file !== 'index.html') {
        await page.setViewportSize({ width: 1100, height: 1000 });
        // Export-only pagination: the generated offline page remains unchanged.
        await page.addStyleTag({ content: `@media print {
          .am-doc { padding:0!important; max-width:none!important; }
          .am-doc-layout { display:block!important; }
          .am-toc,.am-colophon { display:none!important; }
          .am-panel { break-inside:auto!important; border:0!important; overflow:visible!important; }
          .am-panel-head { display:block!important; break-after:avoid; break-inside:avoid; }
          .am-panel-head h2 { display:block!important; padding:8px 0!important; }
          .am-panel-id { display:none!important; }
          .am-panel-body { padding:10px 0!important; }
          .am-diagram,figure,tr { break-inside:avoid; }
          .am-md th,.am-md td { min-width:0!important; }
          .am-md p { orphans:3; widows:3; }
        }` });
        if (file === '07-before-after.html') {
          await page.addStyleTag({ content: '@media print { .am-panel { break-inside:avoid!important; } }' });
        }
        await page.pdf({ path: path.join(root, 'pdf', file.replace('.html', '.pdf')), format: 'A4', printBackground: true,
          margin: { top: '12mm', right: '12mm', bottom: '12mm', left: '12mm' } });
      }
    }
    await page.goto(pathToFileURL(path.join(root, 'index.html')).href);
    const links = await page.locator('a[href]').evaluateAll(nodes => nodes.map(n => n.href).filter(href => href.startsWith('file:')));
    for (const link of links) expect(fs.existsSync(fileURLToPath(new URL(link))), link).toBe(true);
    const video = page.locator('video');
    await expect(video).toHaveCount(1);
    await expect.poll(() => video.evaluate(v => v.readyState)).toBeGreaterThanOrEqual(1);
    await video.evaluate(async v => { v.muted = true; await v.play(); });
    await expect.poll(() => video.evaluate(v => v.currentTime)).toBeGreaterThan(0.2);
    await video.evaluate(v => v.pause());
    const media = await video.evaluate(v => ({ duration: v.duration, width: v.videoWidth, height: v.videoHeight, error: v.error?.message || null }));
    expect(media.width).toBe(1920); expect(media.height).toBe(1080); expect(media.error).toBeNull();
    expect(media.duration).toBeCloseTo(60, 1);
    if (videoOnly) {
      await page.setViewportSize({ width: 2160, height: 1440 });
      for (const second of [2, 14, 22, 42, 58]) {
        await video.evaluate((v, t) => new Promise((resolve, reject) => {
          const timer = setTimeout(() => reject(new Error('Video seek timed out')), 10000);
          v.addEventListener('seeked', () => { clearTimeout(timer); resolve(); }, { once: true });
          v.currentTime = t;
        }), second);
        await video.screenshot({ path: path.join(output, `frame-${second}.png`) });
      }
    }
    expect(errors).toEqual([]); expect(network).toEqual([]);
    fs.writeFileSync(videoOnly ? path.join(output, 'validation.json') : path.join(root, quick ? 'quick-validation.json' : 'validation.json'), JSON.stringify({ checkedAt: new Date().toISOString(), results, media, localLinks: links.length, pageErrors: errors, externalRequests: network }, null, 2));
    console.log(JSON.stringify({ pages: files.length, viewportChecks: results.length, media, localLinks: links.length }));
  } finally { await browser.close(); }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
