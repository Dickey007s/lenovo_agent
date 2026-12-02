// One real provider batch, public sample minutes only; never submit excluded candidates.
const { chromium, expect } = require('../../apps/web/node_modules/@playwright/test');
const { mkdirSync, writeFileSync } = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const web = process.env.DEMO_WEB_URL || 'http://127.0.0.1:3037';
const api = process.env.DEMO_API_URL || 'http://127.0.0.1:8037';
const stamp = new Date().toISOString().replace(/[:.]/g,'');
const owner = 'qa-selected-minutes-'+stamp;
const dir = path.resolve('outputs/research/demo2-selected-minutes-'+stamp);
const sha = s => createHash('sha256').update(s).digest('hex');
async function run() {
  mkdirSync(dir,{recursive:false});
  const browser=await chromium.launch({channel:'msedge'});
  const result={starts:[]};
  try {
    const p=await browser.newPage({viewport:{width:1440,height:1000}});
    await p.route(api+'/v1/harness/**',r=>r.continue({headers:{...r.request().headers(),'x-user-id':owner}}));
    p.on('request',r=>{
      if(r.method()==='POST' && r.url()===api+'/v1/harness/runs'){
        const b=r.postDataJSON();
        result.starts.push({input:sha(b.instruction),policy:b.execution_policy,simulated:Boolean(b.simulated),
          payloadKeys:Object.keys(b).sort()});
      }
    });
    await p.goto(web);
    await p.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}).click();
    const g=p.getByRole('region',{name:'多任务待办',exact:true});
    await g.getByText('从会议纪要拆分待办').click();
    await g.getByRole('button',{name:'载入示例纪要'}).click();
    const promise=p.waitForResponse(r=>r.url()===api+'/v1/harness/minutes/split',{timeout:95000});
    await g.getByRole('button',{name:'拆分待办',exact:true}).click();
    const split=await (await promise).json();
    result.method=split.method; result.candidates=split.todos.length;
    if(!['model','rules'].includes(split.method)||split.todos.length!==3)throw Error('expected three candidates and a known split method');
    const hr=split.todos.findIndex(t=>t.source_quote?.includes('外卖商户BD岗位JD.docx'));
    if(hr<0)throw Error('no grounded JD candidate');
    for(let i=0;i<3;i++)if(i!==hr){
      const cb=g.getByRole('checkbox',{name:'纳入待办 '+(i+1),exact:true});
      if(await cb.isChecked())await cb.uncheck();
    }
    const instruction='从《外卖商户BD岗位JD.docx》整理岗位学历和沟通要求，保留优秀者可放宽的条件，附原文，不评价候选人。';
    await g.getByLabel('待办 '+(hr+1),{exact:true}).fill(instruction);
    result.startsBeforeConfirm=result.starts.length;
    await g.screenshot({path:path.join(dir,'selected.png')});
    const receipt=p.waitForResponse(r=>r.url()===api+'/v1/harness/runs'&&r.request().method()==='POST');
    await g.getByRole('button',{name:'开始所选待办（1）'}).click();
    const response=await receipt, s=(await response.json()).run;
    await expect(g.getByRole('button',{name:'查看任务',exact:true})).toHaveCount(1);
    if(response.status()!==202||result.startsBeforeConfirm!==0||result.starts[0]?.input!==sha(instruction)
      ||result.starts[0].simulated||result.starts[0].policy!=='automatic_readonly')throw Error('unexpected Run receipt');
    const deadline=Date.now()+600000;
    while(Date.now()<deadline){
      const res=await fetch(api+'/v1/harness/runs/'+s.run_id,{headers:{'x-user-id':owner},signal:AbortSignal.timeout(10000)});
      if(!res.ok)throw Error('snapshot HTTP '+res.status);
      const r=await res.json();
      result.run={id:r.run_id,task:r.task_id,status:r.status,route:r.topology_admission?.mode,calls:r.budget?.model_calls_used,
        plannerCalled:r.model_receipt?.called,execution:(r.worker_runs||[]).map(w=>({called:w.model_called,used:w.output_used})),
        findings:r.result?.findings?.length,anchored:r.result?.findings?.filter(f=>f.evidence_anchors?.length).length};
      if(['completed','failed','stopped'].includes(r.status))break;
      await new Promise(resolve=>setTimeout(resolve,1500));
    }
    if(result.run.status!=='completed'||result.starts.length!==1)throw Error('one completed run not observed');
    await expect(g.locator('.todo-total')).toHaveText('1 / 1 项已完成');
    await g.screenshot({path:path.join(dir,'receipt.png')});
  } catch(e) {result.error=e.message;process.exitCode=1}
  finally {writeFileSync(path.join(dir,'report.json'),JSON.stringify(result,null,2),{flag:'wx'});await browser.close()}
  console.log(dir,result);
}
run().catch(e=>{console.error(e.message);process.exitCode=1});
