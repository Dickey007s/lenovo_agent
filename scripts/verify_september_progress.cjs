const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(__dirname, '..');
const dir = path.join(root, 'docs/reports/september-progress-20261010');
const url = pathToFileURL(path.join(dir, 'index.html')).href;
fs.mkdirSync(path.join(dir, 'checks'), {recursive:true});
(async () => {
  const browser = await chromium.launch({channel:'msedge', headless:true});
  const results = [];
  try {
    for (const width of [1920,1440,390]) {
      const page = await browser.newPage({viewport:{width,height:width===390?844:1080}});
      const errors = [], network = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('request', request => {if (/^https?:/.test(request.url())) network.push(request.url());});
      await page.goto(url);
      await page.locator('body > footer').scrollIntoViewIfNeeded();
      await page.evaluate(async () => {document.querySelectorAll('img').forEach(im=>im.loading='eager');await Promise.all([...document.images].map(im=>im.decode().catch(()=>{})));});
      const links = await page.locator('[href],[src]').evaluateAll(els => els.flatMap(el => ['href','src'].map(attr=>el.getAttribute(attr)).filter(Boolean)));
      for (const link of links.filter(link=>link.startsWith('#') && link.length>1)) {
        if (!await page.evaluate(id=>Boolean(document.getElementById(id)),decodeURIComponent(link.slice(1)))) throw new Error(`Missing section ${link}`);
      }
      for (const link of links) if (!/^(#|https?:|data:)/.test(link)) {
        if (!fs.existsSync(path.resolve(dir,decodeURIComponent(link.split('#')[0])))) throw new Error(`Missing ${link}`);
      }
      await page.getByRole('button',{name:'显示讲稿',exact:true}).click();
      await expect(page.locator('.speaker').first()).toBeVisible();
      await page.getByRole('button',{name:'隐藏讲稿',exact:true}).click();
      await expect(page.locator('.speaker').first()).toBeHidden();
      for (const key of ['before','after','current','calm']) {
        await page.locator(`[data-compare="${key}"]`).click();
        await expect(page.locator('#compare-image')).toHaveAttribute('src',`assets/${key}.png`);
        await page.locator('#compare-image').evaluate(im=>im.decode());
        await page.locator('#compare-zoom').click();
        await expect(page.locator('#image-dialog')).toBeVisible();
        await expect(page.locator('#image-large')).toHaveAttribute('src',new URL(`assets/${key}.png`,url).href);
        await page.keyboard.press('Escape');
        await expect(page.locator('#image-dialog')).not.toBeVisible();
      }
      for (const key of ['swarm','loop']) {
        await page.locator(`[data-flow="${key}"]`).click();
        await page.locator('#flow-image').evaluate(im=>im.decode());
        await expect(page.locator('#flow-image')).toHaveAttribute('src',`assets/${key}.png`);
      }
      let videos=0;
      const cases = page.locator('.change-case');
      await expect(cases).toHaveCount(6);
      for (const item of await cases.all()) {
        if (await item.getAttribute('open') !== null) await item.locator('summary').click();
        await item.locator('summary').focus();
        await page.keyboard.press('Enter');
        await expect(item.locator('.case-verdict')).toBeVisible();
        expect(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)).toBeLessThanOrEqual(0);
        await item.locator('summary').press('Enter');
        await expect(item.locator('.case-verdict')).toBeHidden();
      }
      await cases.first().locator('summary').click();
      for (const key of ['ambiguous','missing','exact']) {
        await page.locator(`[data-evidence="${key}"]`).click();
        await expect(page.locator(`[data-evidence="${key}"]`)).toHaveAttribute('aria-pressed','true');
        await expect(page.locator('#evidence-state')).toContainText(key==='exact'?'唯一位置':key==='ambiguous'?'保留歧义':'没有位置');
      }
      for (const block of await page.locator('.video-block').all()) {
        await block.locator('summary').click();
        const video = block.locator('video');
        await video.evaluate(async v=>{await v.play();});
        await expect.poll(()=>video.evaluate(v=>v.currentTime),{timeout:10000}).toBeGreaterThan(.1);
        await video.evaluate(v=>v.pause());
        await block.locator('summary').click();
        videos++;
      }
      const overflow=await page.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-innerWidth));
      if (overflow || errors.length || network.length) throw new Error(JSON.stringify({width,overflow,errors,network}));
      const broken = await page.locator('img:not(#image-large)').evaluateAll(imgs=>imgs.filter(im=>!im.complete||im.naturalWidth===0).map(im=>im.src));
      if (broken.length) throw new Error(`Broken images ${broken}`);
      await page.evaluate(()=>window.scrollTo(0,0));
      await page.screenshot({path:path.join(dir,`checks/top-${width}.png`)});
      await page.locator('#cases').scrollIntoViewIfNeeded();
      await page.screenshot({path:path.join(dir,`checks/case-${width}.png`)});
      await page.locator('#evidence-capture').scrollIntoViewIfNeeded();
      await page.locator('#improvements').screenshot({path:path.join(dir,`checks/improvements-${width}.png`),style:'header.top { visibility: hidden; }'});
      await page.locator('#evidence-capture').screenshot({path:path.join(dir,`checks/evidence-${width}.png`),style:'header.top { visibility: hidden; }'});
      await page.locator('.wave-replay').screenshot({path:path.join(dir,`checks/waves-${width}.png`),style:'header.top { visibility: hidden; }'});
      await page.screenshot({path:path.join(dir,`checks/full-${width}.png`),fullPage:true});
      results.push({width,overflow,errors,network,localResourceReferences:links.length,videoPlays:videos,comparisonStates:4,evidenceStates:3,improvementCases:6,keyboardCaseToggle:true,flowStates:2,dialogEscape:true,speakerToggle:true});
      await page.close();
    }
    fs.writeFileSync(path.join(dir,'report-checks.json'),JSON.stringify({date:'2026-10-10',scope:'Offline report only; no product or provider calls',results},null,2));
    console.log(JSON.stringify(results,null,2));
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
