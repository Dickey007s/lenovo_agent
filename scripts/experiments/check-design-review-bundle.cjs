// Check the extracted folder as a recipient, with no dev server and no network.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {fileURLToPath, pathToFileURL} = require('node:url');
const {createHash} = require('node:crypto');
const {chromium} = require('../../apps/web/node_modules/@playwright/test');

async function verify(root) {
  const index = pathToFileURL(path.join(root, 'index.html')).href;
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'manifest.json'), 'utf8'));
  const external = [], errors = [], visited = [];
  for (const r of manifest.records) {
    const bytes = fs.readFileSync(path.join(root, r.path));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), r.sha256, r.path);
  }
  const browser = await chromium.launch({channel:'msedge'});
  try {
    const ctx = await browser.newContext({offline:true});
    const page = await ctx.newPage();
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (/^https?:/.test(r.url())) external.push(r.url()); });
    await page.goto(index);
    const targets = await page.locator('a[href]').evaluateAll(els => els.map(el => el.href));
    const local = [...new Set(targets.filter(u => u.startsWith('file:') && !u.startsWith(index+'#')))];
    assert.ok(local.length >= 17 && targets.some(u => u.startsWith('https://www.figma.com/design/')));
    for (const url of local) {
      const filename = fileURLToPath(url);
      const rel = path.relative(root, filename);
      assert.ok(!rel.startsWith('..') && !path.isAbsolute(rel) && fs.statSync(filename).isFile(), rel);
    }
    await page.goto(new URL('original/prototype/index.html', index).href);
    const plates = await page.locator('a[href]').evaluateAll(els => els.map(el => el.href));
    assert.equal(new Set(plates).size, 10);
    for (const url of plates) {
      await page.goto(url);
      const dimensions = await page.locator('img').evaluateAll(async els => Promise.all(els.map(async el => {
        await el.decode(); return [el.naturalWidth, el.naturalHeight];
      })));
      assert.ok(dimensions.length && dimensions.every(([w,h]) => w>0 && h>0), url);
      visited.push(path.basename(fileURLToPath(url)));
    }
    await page.goto(new URL('review/meeting.html', index).href);
    const tour = ['查看本次选择','查看运行回执','查看分工依据','返回运行回执','核对两条原文','返回运行回执','返回本次选择','返回候选'];
    for (const label of tour) await page.getByRole('link',{name:label,exact:true}).click();
    await page.getByRole('heading',{name:'周会候选待办',exact:true}).waitFor();
    let doubleStopTransitions = 0;
    if (manifest.records.some(r=>r.path==='review/stops.html')) {
      await page.goto(index);
      await page.getByRole('link',{name:'图 11 两种停点',exact:true}).click();
      for(const [label,section] of [
        ['查看为何未启动','blocked'],['比较模拟停点','judgment'],['返回模拟记录','sim']
      ]) {
        await page.getByRole('link',{name:label,exact:true}).click();
        assert.equal(new URL(page.url()).hash, '#'+section);
        doubleStopTransitions++;
      }
      await page.goto(new URL('review/stops.html',index).href);
      for(const [label,section] of [['核对学历与放宽条件','source'],['比较模拟交付','mismatch']]){
        await page.getByRole('link',{name:label,exact:true}).click();
        assert.equal(new URL(page.url()).hash,'#'+section);
        doubleStopTransitions++;
      }
      for(const width of [390,1440]){
        await page.setViewportSize({width,height:900});
        await page.goto(index);
        assert.ok(await page.getByRole('link',{name:'三场景会议验收台账',exact:true}).isVisible());
        const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-window.innerWidth);
        assert.ok(overflow<=1,'index overflows at '+width+': '+overflow);
      }
    }
    const video = await page.evaluate(async url => {
      const v = document.createElement('video');
      await new Promise((resolve,reject) => {
        const timeout = setTimeout(() => reject(Error('video metadata timeout')), 10000);
        const end = cb => () => {clearTimeout(timeout); cb();};
        v.onloadedmetadata=end(resolve); v.onerror=end(() => reject(Error('video cannot be decoded'))); v.src=url;
      });
      return [v.videoWidth, v.videoHeight, v.duration];
    }, new URL('review/meeting.mp4', index).href);
    assert.ok(video.every(x => Number.isFinite(x) && x>0));
    assert.deepEqual(external, []); assert.deepEqual(errors, []);
    return {records:manifest.records.length, localLinks:local.length, visited, interactions:tour.length, doubleStopTransitions, video, external, errors};
  } finally {await browser.close();}
}
verify(path.resolve(process.argv[2])).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e);process.exitCode=1;});
