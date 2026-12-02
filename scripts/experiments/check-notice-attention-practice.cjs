const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
const {chromium}=require('../../apps/web/node_modules/@playwright/test');

(async()=>{
 const browser=await chromium.launch({channel:'msedge'}), calls=[],errors=[];
 try {
  const ctx=await browser.newContext({offline:true}), p=await ctx.newPage();
  p.on('pageerror',e=>errors.push(e.message));p.on('request',r=>{if(/^https?:/.test(r.url()))calls.push(r.url())});
  for(const width of [390,1440]){
   await p.setViewportSize({width,height:900});await p.goto(pathToFileURL(path.resolve(process.argv[2])).href);
   assert.equal(await p.locator('.row').count(),9);assert.equal(await p.locator('.hint').count(),2);
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth-innerWidth<=1));
   await p.locator('summary').nth(1).click();assert.ok(await p.locator('details[open]').isVisible());
   const check=p.getByRole('button',{name:'对照归档答案'}), status=p.getByRole('status');
   await check.click();assert.match(await status.innerText(),/5\/9.*修好 0 栏，误改 0/);
   await p.locator('#sheets section').nth(1).locator('.row').nth(2).getByLabel('J1').check();
   assert.equal(await status.innerText(),'');await check.click();assert.match(await status.innerText(),/6\/9.*修好 1/);
   const b=p.locator('#sheets section').nth(2).locator('.row').first();
   await b.getByLabel('待核').uncheck();await b.locator('input[type=date]').fill('2025-07-08');await b.getByLabel('J8').check();
   await p.locator('#sheets section').first().locator('.row').nth(2).getByRole('combobox').selectOption('现场');
   await check.click();assert.match(await status.innerText(),/6\/9.*修好 2 栏，误改 1 栏/);
   await p.getByRole('button',{name:'还原原稿'}).click();await check.click();assert.match(await status.innerText(),/5\/9.*修好 0 栏，误改 0/);
  }
  assert.deepEqual(calls,[]);assert.deepEqual(errors,[]);console.log('practice only: two viewports, source, repair, regression, reset; no external requests or submissions');
 } finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
