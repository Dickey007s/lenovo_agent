const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('C:/Users/73811/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
const root = path.resolve(__dirname, '../docs/deliverables/copilot-20261019');
const out = path.resolve(__dirname, '../outputs/copilot-word-20261020');
async function main() {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 1100 }, deviceScaleFactor: 2 });
    await page.route(/^https?:/, route => route.abort());
    const documents = [];
    for (const name of fs.readdirSync(root).filter(n => /^0[1-8]-.*\.html$/.test(n)).sort()) {
      await page.goto(pathToFileURL(path.join(root, name)).href);
      await page.evaluate(async () => { await document.fonts.ready; await Promise.all([...document.images].map(i => i.decode())); });
      const diagrams = page.locator('.am-panel-body .am-diagram');
      for (let i = 0; i < await diagrams.count(); i++) {
        const figure = diagrams.nth(i);
        const png = path.join(out, `${name}-${i}.png`);
        await figure.screenshot({ path: png });
        await figure.evaluate((el, src) => { el.setAttribute('data-word-image', src); }, png);
      }
      documents.push(await page.evaluate(name => ({
        name, title: document.querySelector('h1')?.textContent,
        intro: document.querySelector('.am-intro')?.innerHTML || '',
        panels: [...document.querySelectorAll('.am-panel')].map(panel => ({
          heading: panel.querySelector('h2')?.textContent || '', body: panel.querySelector('.am-panel-body')?.innerHTML || '',
        })),
      }), name));
    }
    fs.writeFileSync(path.join(out, 'documents.json'), JSON.stringify(documents, null, 2));
    console.log(`Prepared ${documents.length} documents with captured diagrams`);
  } finally { await browser.close(); }
}
main().catch(e => { console.error(e); process.exitCode = 1; });
