const fs=require('node:fs');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {createRequire}=require('node:module');
const root=path.resolve(__dirname,'..');
const req=createRequire(path.join(root,'apps/web/package.json'));
const {chromium,expect}=req('@playwright/test');
const folder=path.join(root,'docs/showcase/office-agent-20261024');
const cases=require(path.join(folder,'cases.js'));
const out=path.resolve(root,process.env.SHOWCASE_VALIDATION_DIR||'outputs/showcase-live-20261026/validation');
const entry=pathToFileURL(path.join(folder,'index.html')).href;
async function run(){
  fs.mkdirSync(out,{recursive:true});
  const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
  const report={viewports:[],caseStepChecks:0,interactions:[],errors:[],network:[]};
  try{
    for(const viewport of [{width:1920,height:1080},{width:1440,height:1000},{width:768,height:1024},{width:390,height:844}]){
      const page=await browser.newPage({viewport});
      page.on('pageerror',e=>report.errors.push(e.message));
      page.on('request',r=>{if(/^https?:/.test(r.url()))report.network.push(r.url());});
      await page.goto(entry);
      for(const item of cases){
        await page.locator(`#tab-${item.group}`).click();
        await page.locator(`[data-case="${item.id}"]`).click();
        await expect(page.locator('#case-title')).toHaveText(item.title);
        await expect(page.locator('#instruction')).toHaveText(item.instruction);
        for(let i=0;i<item.steps.length;i++){
          await expect(page.locator('#screen')).toHaveAttribute('src',`images/${item.id}-${i+1}.png`);
          await expect.poll(()=>page.locator('#screen').evaluate(e=>e.complete&&e.naturalWidth===1920&&e.naturalHeight===1200)).toBe(true);
          await expect(page.locator('#quick-title')).toHaveText(item.steps[i][0]);
          expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
          report.caseStepChecks++;
          if(i<item.steps.length-1)await page.getByRole('button',{name:'截图下一步',exact:true}).click();
        }
        await expect(page.getByRole('button',{name:'截图下一步',exact:true})).toBeDisabled();
        await page.getByRole('button',{name:'重新演示',exact:false}).click();
        await expect(page.locator('#quick-counter')).toHaveText(`1 / ${item.steps.length}`);
        await page.locator('.boundary summary').click();
        await expect(page.locator('#boundary')).toHaveText(item.boundary);
        await page.locator('.boundary summary').click();
      }
      await page.goto(entry+'#send/3');
      expect(await page.locator('#screen').evaluate(e=>Math.abs(e.getBoundingClientRect().width-e.parentElement.getBoundingClientRect().width))).toBeLessThan(1);
      if(viewport.width>800){const story=await page.locator('.story').boundingBox();const library=await page.locator('.case-library').boundingBox();expect(library.x).toBeGreaterThan(story.x+story.width);}
      await page.getByRole('button',{name:'放大当前系统截图'}).click();
      await expect(page.getByRole('dialog')).toBeVisible();
      await expect(page.locator('#large-screen')).toHaveAttribute('src','images/send-3.png');
      await expect(page.locator('#actual-size')).toHaveAttribute('aria-pressed','true');
      expect(await page.locator('#large-screen').evaluate(e=>e.getBoundingClientRect().width)).toBe(1920);
      await page.getByRole('button',{name:'适应窗口',exact:true}).click();
      await page.keyboard.press('ArrowRight');
      await expect(page.locator('#large-screen')).toHaveAttribute('src','images/send-4.png');
      await page.screenshot({path:path.join(out,`lightbox-${viewport.width}.png`)});
      await page.keyboard.press('Escape');
      await expect(page.getByRole('button',{name:'放大当前系统截图'})).toBeFocused();
      await page.locator('#tab-1').focus();await page.keyboard.press('ArrowRight');
      await expect(page.locator('#tab-2')).toBeFocused();
      await expect(page.locator('#tab-2')).toHaveAttribute('aria-selected','true');
      await page.reload();await expect(page.locator('#tab-2')).toHaveAttribute('aria-selected','true');
      await page.locator('[data-case="swarm"]').click();await page.goBack();await expect(page.locator('#case-title')).toHaveText(cases.find(c=>c.id==='batch').title);
      await page.goto(entry+'#invalid/999');await expect(page.locator('#case-title')).toHaveText(cases[0].title);
      await expect(page.locator('#screen')).toHaveAttribute('src',`images/${cases[0].id}-${cases[0].steps.length}.png`);
      await page.locator('#copy').click();await expect(page.locator('#toast')).toHaveClass('visible');
      await expect(page.locator('#toast')).not.toHaveClass('visible');
      await page.goto(entry+'#swarm/2');
      await page.screenshot({path:path.join(out,`showcase-${viewport.width}.png`),fullPage:true});
      await page.goto(entry+'#send/3');await page.screenshot({path:path.join(out,`human-${viewport.width}.png`),fullPage:true});
      report.viewports.push(viewport);await page.close();
    }
    const page=await browser.newPage();await page.goto(entry);
    await page.locator('#screen').evaluate(e=>e.src='images/nonexistent-test.png');
    await expect(page.locator('#image-error')).toBeVisible();await page.locator('#retry-image').click();
    await expect(page.locator('#image-error')).toBeHidden();await page.close();
    report.interactions=['case selection','three capability tabs',`${cases.reduce((n,c)=>n+c.steps.length,0)}-step navigation`,'restart','boundary disclosure','restored right sidebar','uncropped screenshots','lightbox','native-size default','keyboard arrows','Escape and focus restoration','tab keyboard navigation','hash reload','browser back','invalid hash clamp','copy or explicit fallback','missing-image recovery'];
    expect(report.errors).toEqual([]);expect(report.network).toEqual([]);
    report.status='passed';fs.writeFileSync(path.join(out,'validation.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
  }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
