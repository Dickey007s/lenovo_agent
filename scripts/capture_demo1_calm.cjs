const fs = require('node:fs');
const path = require('node:path');
const {chromium,expect} = require('../apps/web/node_modules/@playwright/test');
const root = path.resolve(__dirname,'..');
const out = path.join(root,'outputs/demo1-calm-20261010');
fs.mkdirSync(out,{recursive:true});
const saved = JSON.parse(fs.readFileSync(path.join(root,'docs/reports/demo1-real-task-20261010/snapshot.json'),'utf8'));
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 const results=[];
 try {
  for (const width of [1920,390]) {
   const context=await browser.newContext({viewport:{width,height:width===390?844:1200}});
   await context.addInitScript(id=>sessionStorage.setItem('office-agent:forte-public-office:active-run',id),saved.run_id);
   const page=await context.newPage();
   const errors=[],mutations=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('**/v1/**',route=>{
    if (!['GET','HEAD','OPTIONS'].includes(route.request().method())) {mutations.push(route.request().url());return route.abort();}
    return route.continue();
   });
   await page.goto('http://localhost:3000/');
   await expect(page.getByTestId('task-delivery-ledger')).toContainText('2 份成果文件已生成');
   await expect(page.locator('.loop-controls')).toHaveCount(0);
   await expect(page.locator('.loop-round-tabs')).toHaveCount(0);
   await expect(page.getByTestId('topology-admission')).toBeHidden();
   await expect(page.locator('.delivery-business-warning')).toBeVisible();
   await page.screenshot({path:path.join(out,`live-${width}.png`),fullPage:true});
   await page.getByTestId('task-delivery-ledger').getByRole('button',{name:'查看成果'}).click();
   await expect(page.locator('.workspace-artifacts')).toBeVisible();
   await expect(page.getByRole('button',{name:'下载成果',exact:true})).toHaveCount(2);
   await page.screenshot({path:path.join(out,`result-${width}.png`),fullPage:true});
   const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
   expect(overflow).toBeLessThanOrEqual(0);
   expect(errors).toEqual([]);expect(mutations).toEqual([]);
   results.push({width,overflow,errors,mutations,runId:saved.run_id,scope:'Real API saved Run, read-only revisit; not new execution'});
   await context.close();
  }
  fs.writeFileSync(path.join(out,'live-checks.json'),JSON.stringify(results,null,2));
  console.log(JSON.stringify(results,null,2));
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
