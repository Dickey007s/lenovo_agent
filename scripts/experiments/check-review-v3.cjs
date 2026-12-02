const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('../../apps/web/node_modules/@playwright/test');

async function check(root, png) {
  const url = name => pathToFileURL(path.resolve(root, name)).href;
  const browser = await chromium.launch({channel:'msedge'});
  try {
    const ctx = await browser.newContext({offline:true});
    const page = await ctx.newPage();
    const network = [], errors = [];
    page.on('request', r => { if (/^https?:/.test(r.url())) network.push(r.url()); });
    page.on('pageerror', e => errors.push(e.message));
    for (const width of [390,1440]) {
      await page.setViewportSize({width,height:900});
      await page.goto(url('index.html'));
      await page.getByRole('link',{name:'图 16 澄清后重判',exact:true}).click();
      assert.equal(await page.title(),'图 16 澄清后重判');
      await page.goto(url('index.html'));
      await page.getByRole('link',{name:'图 11 两种停点',exact:true}).click();
      for (const [label,id] of [['收起全部流程','live-folded'],['展开全部流程','live'],
        ['对照模拟记录','sim'],['收起全部流程','sim-folded'],['展开全部流程','sim']]) {
        await page.getByRole('link',{name:label,exact:true}).click();
        assert.equal(new URL(page.url()).hash,'#'+id);
      }
      await page.goto(url('review/atlas.html'));
      assert.equal(await page.locator('article').count(),18);
      assert.equal(await page.locator('img').evaluateAll(async imgs=>
        (await Promise.all(imgs.map(async i=>{await i.decode();return i.naturalWidth>0}))).every(Boolean)),true);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      const mobile = page.locator('#f17');
      assert.match(await mobile.innerText(),/PDF 第 31 页.*图题第 32 页/);
    }
    await page.setViewportSize({width:1600,height:1040});
    await page.goto(url('review/map.html'));
    await page.getByRole('button',{name:'Expand all'}).click();
    await page.getByRole('button',{name:'Fit to view'}).click();
    await page.evaluate(()=>new Promise(resolve=>setTimeout(resolve,700)));
    await page.screenshot({path:png,animations:'disabled'});
    assert.ok(fs.statSync(png).size>45000,'map did not render');
    assert.deepEqual(errors,[]); assert.deepEqual(network,[]);
    return {viewports:[390,1440],atlasImages:18,foldTransitionsPerViewport:5,matchedFig16:true,network,errors};
  } finally { await browser.close(); }
}
check(process.argv[2],process.argv[3]).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e);process.exitCode=1;});
