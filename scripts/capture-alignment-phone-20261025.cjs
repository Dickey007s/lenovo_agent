const fs=require('node:fs');
const path=require('node:path');
const {chromium,expect}=require('../apps/web/node_modules/@playwright/test');
const out=path.resolve('outputs/alignment-20261025');
fs.mkdirSync(out,{recursive:true});
(async()=>{
  const browser=await chromium.launch({channel:'msedge'});
  const page=await browser.newPage({viewport:{width:1920,height:1200}});
  const posts=[],errors=[],checks=[];
  page.on('request',r=>{if(r.method()==='POST')posts.push(r.url());});
  page.on('pageerror',e=>errors.push(e.message));
  try{
    await page.goto('http://localhost:3014');
    await page.getByText('材料分歧与人工判断',{exact:true}).first().waitFor();
    await page.getByRole('button',{name:'Demo 1 · 单任务协作',exact:true}).click();
    await page.getByRole('button',{name:/有余额，不等于已收款/}).first().click();
    await page.getByText('返回任务',{exact:true}).waitFor();
    await page.getByRole('navigation',{name:'工作区视图'}).getByRole('button',{name:'任务',exact:true}).click();
    await page.setViewportSize({width:480,height:1500});
    const division=page.getByRole('region',{name:'本次人机分工',exact:true});
    await expect(division).toContainText('1,700,000');
    await division.scrollIntoViewIfNeeded();
    await division.screenshot({path:path.join(out,'missing-division-phone.png')});
    checks.push({image:'missing-division-phone.png',text:await division.innerText()});
    await page.setViewportSize({width:1920,height:1200});
    await page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}).click();
    await page.getByRole('button',{name:/准备周度办公简报/}).first().click();
    await page.getByText('返回任务',{exact:true}).waitFor();
    await page.getByRole('navigation',{name:'工作区视图'}).getByRole('button',{name:'任务',exact:true}).click();
    await page.setViewportSize({width:480,height:1800});
    const graph=page.getByRole('region',{name:'Agent 分工',exact:true});
    await expect(graph).toContainText('本次未新增');
    await graph.scrollIntoViewIfNeeded();
    await graph.screenshot({path:path.join(out,'swarm-phone.png')});
    checks.push({image:'swarm-phone.png',text:await graph.innerText()});
    await page.setViewportSize({width:1920,height:1200});
    await page.getByRole('button',{name:'Demo 3 · 人机共驾',exact:true}).click();
    for(const [title,selector,file] of [
      ['资料摘录与修订','.office-draft-review','draft-phone.png'],
      ['发送前的人工控制','.office-version-changes','send-changes-phone.png'],
      ['材料分歧与人工判断','.office-decision-result','judgment-phone.png'],
    ]){
      await page.setViewportSize({width:1920,height:1200});
      await page.getByRole('button',{name:new RegExp(title)}).first().click();
      const target=page.locator(selector);
      await expect(target).toBeVisible();
      if(selector==='.office-version-changes')await target.locator('summary').click();
      await page.setViewportSize({width:480,height:1500});
      await target.scrollIntoViewIfNeeded();
      await target.screenshot({path:path.join(out,file)});
      checks.push({image:file,text:await target.innerText()});
    }
    if(posts.length||errors.length)throw Error(JSON.stringify({posts,errors}));
  }finally{
    fs.writeFileSync(path.join(out,'readonly-capture.json'),JSON.stringify({date:'2026-10-25',posts,errors,checks},null,2));
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
