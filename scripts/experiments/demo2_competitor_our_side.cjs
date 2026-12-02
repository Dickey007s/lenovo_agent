// Functional observation for the two registered D2 conditions, not a user or competitor score.
const { chromium, expect } = require('../../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { randomUUID, createHash } = require('node:crypto');
const { readFileSync } = fs;
const root = path.resolve(__dirname, '../..');
const materialPath = 'docs/设计方案/用户验收/三场景竞品同题-v1/受试材料.md';
const sheet = readFileSync(path.join(root, materialPath), 'utf8');
const names = ['青枫画册清单', '海棠展签说明'];
const prefix = sheet.match(/处理周会待办[\s\S]*?```text\r?\n([\s\S]*?)\r?\n```/)[1].replace(/\r\n/g,'\n');
const conditions = [...sheet.matchAll(/^\| (D2-[AB]) \| (会末更正：[^|]+?) \|\s*$/gm)];
if (conditions.length !== 2 || !names.every(s => prefix.includes('《'+s+'》'))) throw Error('check protocol source');
const stamp = new Date().toISOString().replace(/[:.]/g,'');
const out = path.join(root, 'outputs/research/demo2-same-task-our-side-'+stamp);
const api = 'http://localhost:8048', web = 'http://localhost:3048';
const local = u => ['localhost','127.0.0.1'].includes(u.hostname);
const delay = ms => new Promise(r=>setTimeout(r,ms));

async function observe(browser, code, closing, workspace) {
  const ctx = await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
  const page = await ctx.newPage(), owner = 'paired-d2-'+randomUUID();
  const report = {condition:code, minutes:prefix+'\n'+closing, candidates:[], starts:[], runs:[]};
  const expected = code==='D2-A' ? names.slice(0,1) : names;
  let allowed = false;
  try {
    await ctx.route('**/*',async route=>{
      const req=route.request(), u=new URL(req.url());
      if (!local(u) || !['3048','8048'].includes(u.port)) return route.abort();
      if (u.port!=='8048') return route.continue();
      if (req.method()==='POST') {
        const b=req.postDataJSON();
        if (u.pathname==='/v1/harness/runs') {
          const permitted=allowed && !b.simulated && b.execution_policy==='automatic_readonly' && !b.action &&
            report.selected?.includes(b.instruction) && !report.starts.some(x=>x.instruction===b.instruction);
          report.starts.push({instruction:b.instruction,permitted});
          if(!permitted)return route.abort();
        } else if(u.pathname!=='/v1/harness/minutes/split'||b.minutes!==report.minutes||b.simulated) return route.abort();
      }
      return route.continue({headers:{...req.headers(),'x-user-id':owner}});
    });
    await page.goto(web);
    await page.getByRole('button',{name:'新建任务',exact:true}).click();
    await page.getByRole('button',{name:'Demo 2 · 自适应执行',exact:true}).click();
    const region=page.getByRole('region',{name:'多任务待办',exact:true});
    await region.getByText('从会议纪要拆分待办',{exact:true}).click();
    await region.getByLabel('会议纪要',{exact:true}).fill(report.minutes);
    const reply=page.waitForResponse(r=>new URL(r.url()).pathname==='/v1/harness/minutes/split',{timeout:95000});
    await region.getByRole('button',{name:'拆分待办',exact:true}).click();
    const response=await reply, split=await response.json();
    report.split_status=response.status(); report.method=split.method; report.correction=split.correction_quote;
    if(!response.ok()||split.correction_quote!==closing) throw Error('split or closing witness mismatch');
    const seen = [];
    for(let i=0;i<split.todos.length;i++){
      const candidate = split.todos[i], box=region.getByLabel('纳入待办 '+(i+1),{exact:true});
      const instruction=await region.getByLabel('待办 '+(i+1),{exact:true}).inputValue();
      const refs=names.filter(n=>instruction.includes(n));
      const initial=await box.isChecked();
      report.candidates.push({instruction,quote:candidate.source_quote,initial});
      if(!candidate.source_quote||!report.minutes.includes(candidate.source_quote)||refs.length!==1||
          !candidate.source_quote.includes(refs[0])||seen.includes(refs[0])) throw Error('unmatched candidate; no dispatch');
      seen.push(refs[0]);
      await box.setChecked(expected.includes(refs[0]));
    }
    report.first_candidates_match = seen.length===expected.length && expected.every(n=>seen.includes(n));
    report.selected=report.candidates.filter(c=>expected.some(n=>c.instruction.includes(n))).map(c=>c.instruction);
    await region.getByText('会末更正原文',{exact:true}).click();
    await expect(region.getByText(closing,{exact:true})).toBeVisible();
    await region.screenshot({path:path.join(out,code+'-before.png')});
    report.starts_before_acceptance=report.starts.length;
    if(report.starts.length || report.selected.length!==expected.length) throw Error('incomplete selection or premature start');
    const pending=[];
    page.on('response',r=>{
      if(r.request().method()==='POST' && new URL(r.url()).pathname==='/v1/harness/runs')
        pending.push(r.json().then(b=>({http:r.status(),id:b.run?.run_id,task:b.run?.task_id})));
    });
    allowed=true;
    await region.locator('.todo-start').click();
    await expect(region.getByRole('button',{name:'查看任务',exact:true})).toHaveCount(expected.length,{timeout:60000});
    const receipts=await Promise.all(pending);
    if(receipts.length!==expected.length||receipts.some(x=>x.http!==202||!x.id||!x.task)||
      new Set(receipts.map(x=>x.task)).size!==expected.length)throw Error('start receipts not verified');
    await region.screenshot({path:path.join(out,code+'-after.png')});
    const deadline=Date.now()+150000;
    for(const {id,task} of receipts){
      let r;
      do {
        const res=await fetch(api+'/v1/harness/runs/'+encodeURIComponent(id),{headers:{'x-user-id':owner},signal:AbortSignal.timeout(10000)});
        if(!res.ok)throw Error('snapshot '+res.status);
        r=await res.json();
        if(['completed','failed','stopped','waiting_input','paused','cancelled'].includes(r.status))break;
        await delay(1200);
      }while(Date.now()<deadline);
      const refs=[...new Set((r.plan?.units||[]).flatMap(u=>u.input_file_refs))];
      report.runs.push({id,task,status:r.status,instruction:r.instruction, calls:r.budget?.model_calls_used,
        planner:r.model_receipt,analysis:r.analysis_receipt,plan_sources:refs.map(x=>workspace.get(x)??'unlisted'),
        result:r.result?.summary??null, findings:r.result?.findings?.length??0, receipt_external:r.contract?.external_action});
    }
  }catch(e){report.error=e.message;process.exitCode=1;}
  finally{await ctx.close();fs.writeFileSync(path.join(out,code+'.json'),JSON.stringify(report,null,2)+'\n',{flag:'wx'});}
  console.log(code,report.candidates.length,report.starts.length,report.runs.map(r=>r.status),report.error??'');
}

(async()=>{
  fs.mkdirSync(out,{recursive:false});console.log(out);
  const res=await fetch(api+'/v1/harness/workspace',{signal:AbortSignal.timeout(10000)});
  if(!res.ok)throw Error('workspace '+res.status);
  const w=await res.json(), files=w.folders.flatMap(f=>f.files), workspace=new Map(files.map(f=>[f.file_ref,f.display_path]));
  const setup={material:materialPath,sha256:createHash('sha256').update(sheet).digest('hex'),file_count:files.length,
    named_file_matches:names.map(n=>[n,files.filter(f=>f.display_label.includes(n)).map(f=>f.display_path)]),
    mode:'one operator, actual UI and API, no participant, no Teams tenant, no business delivery score'};
  fs.writeFileSync(path.join(out,'setup.json'),JSON.stringify(setup,null,2)+'\n',{flag:'wx'});
  const browser=await chromium.launch({channel:'msedge'});
  try{for(const [,code,closing] of conditions)await observe(browser,code,closing,workspace);}
  finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
