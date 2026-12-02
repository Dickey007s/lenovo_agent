const fs=require('node:fs/promises'),p=require('node:path'),{pathToFileURL,fileURLToPath}=require('node:url');
const {chromium,expect}=require('../../apps/web/node_modules/@playwright/test'),assert=require('node:assert/strict');
async function main(){
 const root=p.resolve(__dirname,'../..'),url=pathToFileURL(p.resolve(process.argv[2]||p.join(root,'docs/设计方案/十八图逐图验收.html'))).href;
 const out=p.join(root,'outputs/research','figure-review-'+new Date().toISOString().replace(/[:.]/g,''));
 await fs.mkdir(out);const browser=await chromium.launch({channel:'msedge'}),result=[];
 try{for(const width of [1440,390]){
  const ctx=await browser.newContext({viewport:{width,height:920},offline:true}),page=await ctx.newPage(),errors=[],remote=[];
  page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url()))remote.push(r.url())});
  await page.goto(url);
  for(let i=1;i<=18;i++){
   if(width===390)await page.getByLabel('选择图号').selectOption(String(i));
   else await page.locator('nav a[data-fig="'+i+'"]').click();
   await expect(page.locator('h1')).toHaveText(new RegExp('^图 '+i+'\\s'));
   await page.locator('#image').evaluate(el=>el.decode());
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelector('#image').naturalWidth>0));
   const links=await page.locator('#src a').evaluateAll(els=>els.map(e=>e.href));
   for(const h of links){const u=new URL(h);u.hash='';await fs.access(fileURLToPath(u))}
   if(i===17){assert(links.some(h=>h.endsWith('#page=31'))&&links.some(h=>h.endsWith('#page=32')))}
   if(i===11||i===17)await page.screenshot({path:p.join(out,'fig'+i+'-'+width+'.png'),fullPage:true});
  }
  await page.getByLabel('核对意见').selectOption('需要补证');
  await expect(page.locator('#count')).toContainText('0 / 18');
  await page.getByLabel('观察与依据').fill('设备回归：仅测试导出与回读。');
  await expect(page.locator('#count')).toContainText('1 / 18');
  const wait=page.waitForEvent('download');await page.getByRole('button',{name:'导出核对记录'}).click();
  const d=await wait,fp=await d.path(),record=JSON.parse(await fs.readFile(fp,'utf8'));
  assert.equal(Object.keys(record.records).length,1);assert.equal(record.records['18'].state,'需要补证');
  await page.reload();await expect(page.locator('#count')).toContainText('0 / 18');
  await page.locator('#file').setInputFiles(fp);await expect(page.locator('#count')).toContainText('1 / 18');
  for(const bad of [{...record,pdf:'other'},{...record,records:{'19':record.records['18']}}]){
   await page.locator('#file').setInputFiles({name:'bad.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(bad))});
   await expect(page.getByRole('status')).toContainText('原记录未改变');await expect(page.locator('#note')).toHaveValue(record.records['18'].note);
  }
  assert.deepEqual(errors,[]);assert.deepEqual(remote,[]);result.push({width,figures:18,roundtrip:true,invalid_imports_rejected:2,external_requests:0});
  await ctx.close();
 }}finally{await browser.close()}
 await fs.writeFile(p.join(out,'result.json'),JSON.stringify(result,null,2));console.log(out,result)
}
main().catch(e=>{console.error(e);process.exitCode=1});
