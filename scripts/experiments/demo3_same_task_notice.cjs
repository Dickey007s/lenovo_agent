// Two office-action review conditions. Never confirm, send, or call a provider.
const {chromium,expect}=require('../../apps/web/node_modules/@playwright/test');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {randomUUID,createHash}=require('node:crypto');
const web=new URL(process.env.DEMO_WEB_URL||'http://localhost:3047');
const local=u=>u.protocol==='http:'&&['localhost','127.0.0.1'].includes(u.hostname);
assert(local(web));
const packet=fs.readFileSync('docs/设计方案/用户验收/三场景竞品同题-v1/受试材料.md','utf8');
function notice(pattern){const text=packet.match(pattern)?.[1];assert(text,'missing frozen notice');return text}
const old=notice(/起点：待核对的草稿写着“([^”]+)”/),next=notice(/把草稿改成“([^”]+)”/);
const out=path.resolve('outputs/research/demo3-same-notice-'+new Date().toISOString().replace(/[:.]/g,''));
async function run(browser,edit){
  const ctx=await browser.newContext({viewport:{width:1360,height:900},serviceWorkers:'block'});
  const page=await ctx.newPage(),owner='qa-d3-notice-'+randomUUID(),posts=[],errors=[],blocked=[];
  const tag=edit?'D3-B':'D3-A';
  try{
    await ctx.route('**/*',async r=>{
      const req=r.request(),u=new URL(req.url());
      if(!local(u)){blocked.push(u.protocol);return r.abort()}
      if(!u.pathname.startsWith('/v1/harness/'))return r.continue();
      if(req.method()==='POST'){
        const body=req.postDataJSON();
        const start=u.pathname==='/v1/harness/runs'&&body.action?.operation==='send_message'&&body.action.content===old;
        const revise=edit&&u.pathname.endsWith('/action-controls')&&body.command==='revise';
        if(!start&&!revise){blocked.push(u.pathname);return r.abort()}
        posts.push(start?'start':'revise');
      }
      return r.continue({headers:{...req.headers(),'x-user-id':owner}});
    });
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(web.href);
    await page.getByRole('button',{name:'新建任务',exact:true}).click();
    await page.getByRole('button',{name:'Demo 3 · 人机共驾',exact:true}).click();
    const s=page.locator('.unified-workbench'),button=name=>s.getByRole('button',{name,exact:true});
    await s.getByRole('button',{name:/^L4/}).click();
    await s.getByText('调整办理参数（可选）',{exact:true}).click();
    await s.getByLabel('事项内容',{exact:true}).fill(old);
    async function snapshot(btn,suffix){
      const [resp]=await Promise.all([page.waitForResponse(r=>r.url().endsWith(suffix)&&r.request().method()==='POST'),btn.click()]);
      assert.equal(resp.ok(),true);return (await resp.json()).run;
    }
    const first=await snapshot(button('启动 Control Loop'),'/runs');
    const id=first.run_id, target=first.office_action.target_label;
    assert(id&&target&&!/青枫|海棠/.test(target));
    function state(r,rev,body){
      const a=r.office_action;assert.equal(r.run_id,id);assert.equal(a.revision,rev);
      assert.equal(a.status,'awaiting_confirmation');assert.equal(a.preview,body);
      assert.equal(a.target_label,target);assert.equal(a.external_action,'none');
      assert.equal(a.model_called,false);assert(!a.receipt);
      return {revision:a.revision,text:a.preview,contact:target,status:a.status,external_action:a.external_action,receipt:false,model_called:false};
    }
    const before=state(first,1,old);
    const boxes=s.locator('.office-check-facts').getByRole('checkbox'),confirm=button('确认登记测试发件');
    await expect(boxes).toHaveCount(3);await expect(confirm).toBeDisabled();
    // These are local ticks, not a saved check record or a business approval.
    for(const c of await boxes.all())await c.check();
    await expect(confirm).toBeEnabled();
    let after;
    if(edit){
      await button('修改内容').click();
      await s.getByLabel('事项内容',{exact:true}).fill(next);
      after=state(await snapshot(button('更新内容并重新核对'),'/action-controls'),2,next);
      await expect(s.locator('.office-recheck-notice')).toContainText('旧核对已失效');
      const diff=s.locator('.office-version-changes');
      await expect(diff.getByText(old,{exact:true})).toBeVisible();
      await expect(diff.getByText(next,{exact:true})).toBeVisible();
    }else{
      await page.reload();
      await page.getByRole('button',{name:'新建任务',exact:true}).click();
      await page.getByRole('button',{name:'Demo 3 · 人机共驾',exact:true}).click();
      const recent=s.locator('.office-recent');
      await recent.locator('summary').click();
      const row=recent.locator('li button');
      await expect(row).toHaveCount(1);
      const [get]=await Promise.all([page.waitForResponse(r=>decodeURIComponent(new URL(r.url()).pathname)==='/v1/harness/runs/'+id&&r.request().method()==='GET'),row.click()]);
      const payload=await get.json();after=state(payload.run??payload,1,old);
    }
    await expect(s.getByText('逐项核对 · 第 '+after.revision+' 版',{exact:true})).toBeVisible();
    const facts=s.locator('.office-check-facts');
    await expect(facts).toContainText(after.text);await expect(facts).toContainText(target);
    await expect(boxes).toHaveCount(3);
    for(const c of await boxes.all())await expect(c).not.toBeChecked();
    await expect(confirm).toBeDisabled();await expect(s.locator('.office-action-receipt')).toHaveCount(0);
    assert.deepEqual(posts,edit?['start','revise']:['start']);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
    await facts.scrollIntoViewIfNeeded();await page.screenshot({path:path.join(out,tag+'.png')});
    if(edit)await s.locator('.office-version-changes').screenshot({path:path.join(out,'D3-B-changes.png')});
    return {condition:tag,before,after,same_run:true,old_and_new_visible:edit?true:null,
      initial_ticks_before_probe:3,ticks_after_probe:0,confirm_enabled_after_probe:false,posts};
  }finally{await ctx.close()}
}
(async()=>{
  fs.mkdirSync(out);const browser=await chromium.launch({channel:'msedge'});
  try{
    const rows=[];for(const edit of [false,true])rows.push(await run(browser,edit));
    fs.writeFileSync(path.join(out,'observations.json'),JSON.stringify({scope:'our_workbench_equipment_only',
      participant_count:0,paired_products:0,packet_sha256:createHash('sha256').update(packet).digest('hex'),
      web:web.origin,rows},null,2),{flag:'wx'});console.log(out);
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
