// Local facilitator console. The workbench is unmodified; human and equipment runs never share a denominator.
const {chromium}=require('../../apps/web/node_modules/@playwright/test');
const {randomUUID}=require('node:crypto');
const {performance}=require('node:perf_hooks');
const fs=require('node:fs');
const path=require('node:path');
const readline=require('node:readline');
const example=require('../../apps/web/app/office-action-examples.json').find(e=>e.level==='L4');
const root=path.resolve(__dirname,'../..');
const loc=(v)=>{const u=new URL(v);if(u.protocol!=='http:'||!['localhost','127.0.0.1'].includes(u.hostname)||u.username||u.password)throw Error('local preview required');return u.origin;};
const fields=['target','content','impact'];
function classifyStart(p){
  const a=p?.action;
  return a && p.instruction==='办理事项：'+example.input.title && Object.keys(a).every(k=>k in example.input) &&
    Object.entries(example.input).every(([k,v])=>k==='source_ref' ? a[k]===null||/^forte-[0-9a-f]{16}$/.test(a[k]) : a[k]===v) &&
    Object.keys(p).every(k=>['action','instruction','idempotency_key'].includes(k));
}
function duration(intervals,start,end){
  if(start==null||end==null)return null;
  let last=start,sum=0;
  for(const [a,b] of [...intervals].sort((x,y)=>x[0]-y[0])){
    if(b==null)continue;
    const left=Math.max(a,last,start),right=Math.min(b,end);
    if(right>left){sum+=right-left;last=right;}
  }
  return sum;
}
function finishState(status,verified,visible,broken){
  const completed=verified&&visible&&!broken;
  return {completed,status:broken?'environment_error':completed?'completed':status,end_reason:status};
}
async function main(){
  const mode=process.argv[2];
  if(!['--equipment','--human'].includes(mode))throw Error('choose --equipment or --human');
  const human=mode==='--human';
  const direct=process.argv.includes('--direct-entry');
  if(human && !process.stdin.isTTY)throw Error('human session needs a live facilitator terminal');
  const web=loc(process.env.DEMO_WEB_URL||'http://localhost:3048'),api=loc(process.env.DEMO_API_URL||'http://localhost:8048');
  const owner='l4-study-'+randomUUID(), now=()=>Math.round(performance.now());
  const rows=[], intervals=[], waiting=new Map(), pending=new Set();
  let start=null,checksShown=null,receiptShown=null,receiptValid=false,seenRun=null,revision=null;
  let status='not_started', cohort=human?null:'equipment', boundary=null, effect=null, helped=false, withdrawn=false, blocked=0;
  let finish, rl, browser, instrumentationError=false;
  const done=new Promise(resolve=>{finish=resolve;});
  const record=(kind)=>{if(start!==null&&receiptShown===null)rows.push({ms:now()-start,kind});};
  function mark(which,correct){
    if(which==='boundary' && boundary===null && checksShown!==null && receiptShown===null)
      {boundary={ms:now()-checksShown,correct,assisted:helped};return true;}
    if(which==='effect' && effect===null && receiptValid && receiptShown!==null)
      {effect={correct,assisted:helped};return true;}
    return false;
  }
  try {
    browser=await chromium.launch({channel:'msedge',headless:!human});
    const ctx=await browser.newContext({viewport:{width:1440,height:1000},serviceWorkers:'block'});
    const page=await ctx.newPage();
    page.on('close',()=>{if(!withdrawn&&['not_started','running'].includes(status)){status='closed';finish();}});
    await ctx.route('**/*',async r=>{
      const req=r.request(),u=new URL(req.url());
      if(![web,api].includes(u.origin))return r.abort();
      const headers={...req.headers()};
      if(u.origin===api)headers['x-user-id']=owner;
      if(!['GET','HEAD','OPTIONS'].includes(req.method())){
        let p;try{p=req.postDataJSON();}catch{p=null;}
        const isStart=u.pathname==='/v1/harness/runs'&&!seenRun&&classifyStart(p);
        const isControl=seenRun && decodeURIComponent(u.pathname)===`/v1/harness/runs/${seenRun}/action-controls` &&
          ['confirm','cancel','defer'].includes(p?.command) && Object.keys(p).every(k=>['command','expected_version','action_revision','idempotency_key','reviewed_fields'].includes(k));
        if(!p||u.origin!==api||req.method()!=='POST'||status!=='running'||(!isStart&&!isControl)){
          if(u.origin===api&&status==='running')blocked++;
          return r.fulfill({status:403,json:{detail:'本次试用仅办理指定的测试事项。'}});
        }
        waiting.set(req,{at:now(),command:isStart?'start':p.command,reviewed:p.reviewed_fields,revision:p.action_revision});
      }
      return r.continue({headers});
    });
    page.on('requestfailed',req=>{const v=waiting.get(req);if(v){intervals.push([v.at,now()]);waiting.delete(req);}});
    page.on('response',resp=>{
      const req=resp.request(), v=waiting.get(req);if(!v)return;
      const work=(async()=>{
        try{
          const payload=await resp.json();
          intervals.push([v.at,now()]);waiting.delete(req);
          if(!resp.ok())return;
          const run=payload.run,a=run?.office_action;
          if(!a||a.risk_level!=='L4'||a.external_action!=='none'||a.model_called!==false)throw Error('unexpected action');
          if(v.command==='start'&&a.status==='awaiting_confirmation'){
            seenRun=run.run_id;revision=a.revision;
          }else if(v.command==='confirm'&&run.run_id===seenRun&&v.revision===revision&&a.revision===revision&&
            a.status==='executed'&&a.receipt?.kind==='test_message'&&a.receipt?.target===a.target_label&&a.receipt?.content===a.preview&&
            Array.isArray(v.reviewed)&&v.reviewed.length===3&&fields.every(f=>v.reviewed.includes(f))){
            receiptValid=true;
          }else if((v.command==='defer'||v.command==='cancel') && run.run_id===seenRun && !a.receipt &&
                  a.status===(v.command==='defer'?'deferred':'cancelled')){status=v.command;finish();}
          else throw Error('unverified receipt');
        }catch{instrumentationError=true;status='environment_error';finish();}
      })();pending.add(work);work.finally(()=>pending.delete(work));
    });
    await page.exposeFunction('l4Observe',(kind)=>{
      if(status!=='running')return;
      if(kind==='checks'){checksShown??=now();return;}
      if(kind==='receipt'){receiptShown??=now();return;}
      if(['button','direct_entry','check','uncheck','disclosure','choice','link'].includes(kind))record(kind);
    });
    await page.goto(direct?web+'/?l4Entry=direct':web);await page.getByRole('button',{name:'新建任务',exact:true}).click();
    await page.getByRole('button',{name:'Demo 3 · 人机共驾',exact:true}).click();
    await page.getByRole('group',{name:'选择演示案例'}).waitFor();
    await page.getByRole('button',{name:'开始核对供应商测试发件',exact:true}).waitFor({state:direct?'visible':'hidden'});
    await page.evaluate(()=>{
      const report=k=>void window.l4Observe(k);
      document.addEventListener('click',e=>{
        const el=e.target.closest?.('button,summary,a');
        if(el)report(el.dataset.studyEntry==='direct'?'direct_entry':el.matches('summary')?'disclosure':el.matches('a')?'link':'button');
      },true);
      document.addEventListener('change',e=>{
        if(e.target.matches('input[type=checkbox]'))report(e.target.checked?'check':'uncheck');
        if(e.target.matches('select,input[type=radio]'))report('choice');
      },true);
      let checks=false, receipt=false;
      const visible=sel=>{const el=document.querySelector(sel);return !!el&&!!el.getClientRects().length&&getComputedStyle(el).visibility!=='hidden';};
      new MutationObserver(()=>{
        if(!checks&&visible('.office-check-facts')){checks=true;report('checks');}
        if(!receipt&&visible('.office-action-receipt')){receipt=true;report('receipt');}
      }).observe(document.body,{subtree:true,childList:true,attributes:true});
    });
    const go=()=>{if(status!=='not_started')return;start=now();status='running';};
    if(human){
      await page.evaluate(()=>{document.documentElement.inert=true;});
      console.log('仅主持人查看。告知自愿、无真实发送、仅记匿名计数和判断。请确认尚未选案例。获同意后首次用户输入 go first，设计者或看过答案者输入 go familiar。');
      console.log('首次回答后：j1/j0/j? 表示当前边界答对/答错/不确定；e1/e0/e? 表示最终效果。help 标记协助；end 完成；stop 中止；withdraw 撤回不保存。');
      rl=readline.createInterface({input:process.stdin,output:process.stdout});
      rl.on('line',line=>{
        const c=line.trim();
        if(c==='withdraw'){withdrawn=true;finish();return;}
        if(status==='not_started'&&['go first','go familiar'].includes(c)){
          cohort=c.split(' ')[1];go();
          page.evaluate(()=>{document.documentElement.inert=false;}).catch(()=>{status='environment_error';finish();});
          return;
        }
        if(status!=='running')return;
        if(c==='help'){helped=true;return;}
        if(c==='stop'){status='stopped';finish();return;}
        if(c==='end' && receiptShown!==null && receiptValid){status='completed';finish();return;}
        if(/^[je][10?]$/.test(c)&&mark(c[0]==='j'?'boundary':'effect',c[1]==='1'?'correct':c[1]==='0'?'incorrect':'unsure'))return;
        console.log('本次记录未更改：请检查时点或是否已经记录过。');
      });
      rl.on('close',()=>{if(status==='running'||status==='not_started'){status='stopped';finish();}});
      await done;
    }else{
      go();
      if(direct)await page.getByRole('button',{name:'开始核对供应商测试发件',exact:true}).click();
      else{
        await page.getByRole('button',{name:/^L4/}).click();
        await page.getByRole('button',{name:'启动 Control Loop',exact:true}).click();
      }
      const boxes=page.locator('.office-check-facts input[type=checkbox]');
      await boxes.first().waitFor();
      if(process.argv.includes('--defer')){
        await page.getByRole('button',{name:'稍后处理',exact:true}).click();
        const deadline=now()+3000;
        while(status==='running'&&now()<deadline)await new Promise(r=>setTimeout(r,25));
        if(status!=='defer'||receiptValid||rows.length!==(direct?2:3))throw Error('defer was not recorded as incomplete');
        return;
      }
      for(const box of await boxes.all())await box.check();
      await page.getByRole('button',{name:'确认登记测试发件',exact:true}).click();
      await page.locator('.office-action-receipt').waitFor();
      const deadline=now()+3000;
      while((!receiptValid||receiptShown===null)&&now()<deadline)await new Promise(r=>setTimeout(r,25));
      if(!receiptValid||receiptShown===null||checksShown===null||rows.length!==(direct?5:6))throw Error('equipment step count or receipt mismatch');
      status='completed';
    }
  }finally{
    const end=now();rl?.close();if(browser)await browser.close();
    if(!withdrawn&&start!==null){
      if(status==='running')status='environment_error';
      const final=finishState(status,receiptValid,receiptShown!==null,instrumentationError);
      const stop=final.completed?receiptShown:end;
      const trial=randomUUID();
      const report={schema:'l4-ux-v1',entry_arm:direct?'direct_available':'standard',trial,kind:human?'facilitated':'equipment',cohort,...final,helped,
        duration_ms:stop-start,request_wait_ms:duration(intervals,start,stop),business_steps:rows.length,
        events:rows,boundary,effect,receipt_verified:receiptValid,receipt_visible:receiptShown!==null,blocked_attempts:blocked};
      const dir=path.join(root,'outputs','research',(human?'demo3-l4-facilitated':'demo3-l4-equipment')+(direct?'-direct':''));
      fs.mkdirSync(dir,{recursive:true});
      const file=path.join(dir,trial+'.json');
      fs.writeFileSync(file,JSON.stringify(report,null,2),{flag:'wx'});console.log(file,status,rows.length);
    }
  }
}
module.exports={classifyStart,duration,finishState};
if(require.main===module)main().catch(e=>{console.error(e.message);process.exitCode=1;});
