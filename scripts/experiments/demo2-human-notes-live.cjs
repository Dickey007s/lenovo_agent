const {chromium,expect}=require('../../apps/web/node_modules/@playwright/test');
const fs=require('node:fs'), path=require('node:path');
const example=require('../../docs/evidence/DEMO2-HUMAN-MIXED-20261122.json')[1];
const web=process.env.DEMO_WEB_URL || 'http://localhost:3048';
const out=path.resolve('outputs/research/demo2-human-notes-'+new Date().toISOString().replace(/[:.]/g,''));

async function main(){
  fs.mkdirSync(out);
  const b=await chromium.launch({channel:'msedge'});
  try{
    const p=await b.newPage({viewport:{width:1400,height:930}});
    const posts=[];
    const owner='qa-human-notes-'+process.pid;
    await p.route('**/v1/harness/**',r=>r.continue({headers:{...r.request().headers(),'x-user-id':owner}}));
    p.on('request',r=>{if(r.method()==='POST')posts.push({url:new URL(r.url()).pathname,body:r.postDataJSON()});});
    await p.goto(web);
    await p.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}).click();
    const g=p.getByRole('region',{name:'多任务待办',exact:true});
    await g.getByText('从会议纪要拆分待办').click();
    await g.getByLabel('会议纪要',{exact:true}).fill(example.minutes);
    const pending=p.waitForResponse(r=>r.url().endsWith('/minutes/split'),{timeout:95000});
    await g.getByRole('button',{name:'拆分待办',exact:true}).click();
    const split=await (await pending).json();
    fs.writeFileSync(path.join(out,'split.json'),JSON.stringify({split,simulated:Boolean(posts[0]?.body.simulated)},null,2));
    expect(split.method).toBe('model');expect(split.todos).toHaveLength(1);expect(split.human_followups).toHaveLength(1);
    const notes=g.getByRole('region',{name:'人工跟进线索'});await notes.locator('summary').click();await expect(notes).toContainText('发送');
    expect(posts.map(x=>x.url)).toEqual(['/v1/harness/minutes/split']);
    await g.screenshot({path:path.join(out,'confirmation.png')});
    const created=p.waitForResponse(r=>r.request().method()==='POST' && r.url().endsWith('/runs'));
    await g.getByRole('button',{name:'开始只读待办（1）'}).click();
    const response=await created; expect(response.ok()).toBe(true);
    const run=(await response.json()).run, input=posts[1].body;
    expect(posts).toHaveLength(2);expect(input.instruction).toBe(split.todos[0].instruction);
    expect(input.instruction).toContain('学历');expect(JSON.stringify(input)).not.toMatch(/供应商|小陆|human_followups/);
    expect(input.execution_policy).toBe('automatic_readonly');
    let last=run;const deadline=Date.now()+150000;
    while(!['completed','failed','stopped','waiting_input','paused'].includes(last.status)&&Date.now()<deadline){
      await p.waitForTimeout(1200);
      const r=await p.request.get(response.url()+'/'+run.run_id,{headers:{'x-user-id':owner}});
      expect(r.ok()).toBe(true);last=await r.json();
    }
    const result={posts:posts.map(r=>r.url),beforeConfirm:0,submitted:input.instruction,policy:input.execution_policy,
      run:run.run_id,latest:last.status,modelCalls:last.budget?.model_calls_used};
    fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(result,null,2));
    console.log(out,result);
  } finally{await b.close();}
}
main().catch(e=>{console.error(out,e);process.exitCode=1;});
