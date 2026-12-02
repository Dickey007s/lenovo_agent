// Two fresh browser sessions, the actual default preset, no edits or route overrides.
const { chromium } = require('../../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const sha = x => createHash('sha256').update(x).digest('hex');
const base=process.env.DEMO_WEB_URL || 'http://localhost:3048';
const api=process.env.DEMO_API_URL || 'http://localhost:8048';
const stamp=new Date().toISOString().replace(/[:.]/g,'');
const dir=path.resolve('outputs/research/demo2-default-preset-'+stamp);
const write=(f,v)=>fs.writeFileSync(path.join(dir,f),JSON.stringify(v,null,2),{flag:'wx'});
const checks={
  summary:'吴嘉木4月7日、研发、不开通研发权限，不包含紧急联系人；Python/脚本/数据清洗处理分析，1年以上评测或开发经验，不含加分项；财务栏须通过 ledger 的全部条件。三份各有原文。',
  bd:'大专及以上且优秀者可放宽，沟通表达及谈判技巧。两项原文，不评判候选人。',
  ledger:'绵阳长城其他应收往来行：期初借1500000，本期借方200000、本期贷方空白、期末借1700000。无额外错误或付款风险推断，来源定位该行。'
};
const settled=r=>['completed','failed','stopped','cancelled'].includes(r.status) ||
  (r.status==='waiting_input' && (r.events?.at(-1)?.event_name==='automatic_scope_blocked' ||
    (r.rounds?.at(-1)?.next_step?.decision!=='dispatch_workers' && r.rounds?.at(-1)?.next_step?.recovery_kind)));
const scrub=s=>(s||'').replace(/样例联系人甲（脱敏）/g,'[额外联系人值已隐去]');
async function main(){
  fs.mkdirSync(dir);
  write('protocol.json',{preset:'办公准备 · 自主分工',checks,repeat:2,budgetPerRun:8,
    unit:'three confirmed independent Tasks per session; not independent meetings or a route comparison',
    digest:sha(fs.readFileSync(__filename)),web:base,api});
  const b=await chromium.launch({channel:'msedge'});
  let frozen=null;
  try {
    for(const rep of [1,2]){
      const ctx=await b.newContext(), page=await ctx.newPage(), owner='preset-'+stamp+'-'+rep;
      const posts=[], ids=[];
      const r={rep,owner,runs:[],error:null};
      try{
        await page.route(api+'/v1/harness/**',route=>route.continue({headers:{...route.request().headers(),'x-user-id':owner}}));
        page.on('request',q=>{if(q.method()==='POST' && q.url().startsWith(api+'/'))posts.push(new URL(q.url()).pathname);});
        page.on('response',p=>{if(p.request().method()==='POST'&&p.url()===api+'/v1/harness/runs'){
          const start=p.request().postDataJSON();
          ids.push(p.json().then(({run})=>({id:run.run_id,task:run.task_id,http:p.status(),input:sha(start.instruction),
            readonly:start.execution_policy==='automatic_readonly'&&start.output_preference==='analysis_only'&&!start.action&&!start.simulated})));
        }});
        await page.goto(base);
        await page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}).click();
        const g=page.getByRole('region',{name:'多任务待办',exact:true});
        await g.getByRole('button',{name:'填入示例',exact:true}).click();
        const qs=await g.locator('textarea[id^="todo-"]').evaluateAll(xs=>xs.map(x=>x.value));
        if(qs.length!==3 || !qs.every((q,i)=>q.startsWith(['准备今日办公摘要','整理商务岗位要求','核对一笔往来账'][i]))) throw Error('not the target default preset');
        const hashes=qs.map(sha);
        if(frozen && JSON.stringify(frozen)!==JSON.stringify(hashes))throw Error('inputs changed');
        if(!frozen){frozen=hashes;write('inputs.json',{qs,hashes});}
        if(posts.length)throw Error('unexpected write before start');
        await g.getByRole('button',{name:'开始全部待办',exact:true}).click();
        await g.getByRole('button',{name:'查看任务',exact:true}).nth(2).waitFor({timeout:90000});
        const accepted=r.accepted=await Promise.all(ids);
        if(accepted.length!==3 || new Set(accepted.map(a=>a.task)).size!==3 ||
          !hashes.every(h=>accepted.some(a=>a.input===h&&a.http===202&&a.readonly))) throw Error('different or missing acceptance');
        const deadline=Date.now()+645000;
        let last='';
        do{
          r.runs=await Promise.all(accepted.map(async a=>{
            const res=await fetch(api+'/v1/harness/runs/'+encodeURIComponent(a.id),{headers:{'x-user-id':owner},signal:AbortSignal.timeout(15000)});
            if(!res.ok)throw Error('snapshot '+res.status);
            const s=await res.json();
            return {case:Object.keys(checks)[hashes.indexOf(a.input)],id:a.id,task:a.task,version:s.version,
              status:s.status,settled:Boolean(settled(s)),calls:s.budget?.model_calls_used,
              route:s.topology_admission?.mode,delegated:s.workflow?.state.delegated_count,
              event:s.events?.at(-1)?.event_name,recovery:s.rounds?.at(-1)?.next_step?.recovery_kind,
              summary:scrub(s.result?.summary),findings:(s.result?.findings||[]).map(f=>({
                title:scrub(f.title),fact:scrub(f.fact_summary),detail:scrub(f.detail),
                anchors:(f.evidence_anchors||[]).map(x=>({ref:x.file_ref,start:x.start,end:x.end})),
              }))};
          }));
          const mark=r.runs.map(x=>x.status+'/'+x.calls).join(' ');
          if(mark!==last){console.log(rep,mark);last=mark;}
          if(r.runs.every(x=>x.settled))break;
          if(Date.now()>deadline)throw Error('observation timeout, not completion');
          await page.waitForTimeout(2000);
        }while(true);
        await g.screenshot({path:path.join(dir,'batch-'+rep+'.png')});
      }catch(e){r.error=String(e.message).slice(0,500);process.exitCode=1;}
      finally{write('batch-'+rep+'.json',{...r,posts});await ctx.close();}
    }
  }finally{await b.close();console.log(dir);}
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
