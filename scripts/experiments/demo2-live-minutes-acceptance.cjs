// Browser-to-runtime acceptance for the actual, public sample meeting in the workbench.
const { chromium, expect } = require('../../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const web = process.env.DEMO_WEB_URL || 'http://127.0.0.1:3035';
const api = process.env.DEMO_API_URL || 'http://127.0.0.1:8035';
const stamp = new Date().toISOString().replace(/[:.]/g, '');
const owner = 'qa-minutes-' + stamp;
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const sha = value => createHash('sha256').update(value).digest('hex');
const cases = [
  { id: 'bd', file: '外卖商户BD岗位JD.docx', checks: ['学历', '沟通', '放宽', '门槛', '候选人'] },
  { id: 'ledger', file: '2026往来明细.xlsx', checks: ['绵阳长城', '其他应收往来', '期初', '借方', '贷方', '期末', '方向', '空白', '核销', '风险'] },
  { id: 'onboard', file: '3月20日-4月20日入职时间表.csv', checks: ['吴嘉木', '日期', '岗位', '备注', '人事操作'] },
];

async function batch(browser, n, catalog) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
  const page = await context.newPage();
  const accepted = [], writes = [], startReceipts = [], errors = [];
  const result = { batch: n, split: null, items: [], accepted, runs: [], errors };
  await page.route(api + '/v1/harness/**', route => route.continue({
    headers: { ...route.request().headers(), 'x-user-id': owner },
  }));
  page.on('request', req => {
    if (req.url().startsWith(api + '/v1/harness/') && req.method() === 'POST') writes.push(new URL(req.url()).pathname);
  });
  page.on('pageerror', e => errors.push(e.name));
  page.on('response', response => {
    if (response.url() !== api + '/v1/harness/runs' || response.request().method() !== 'POST') return;
    startReceipts.push((async () => {
      const body = response.request().postDataJSON();
      const { run } = await response.json();
      accepted.push({ id: run?.run_id, task: run?.task_id, status: response.status(), input: sha(body.instruction),
        readOnly: body.output_preference === 'analysis_only' && body.execution_policy === 'automatic_readonly' && !body.action,
        simulated: Boolean(body.simulated), maxCalls: body.loop?.max_model_calls });
    })());
  });
  try {
    await page.goto(web);
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    const group = page.getByRole('region', { name: '多任务待办', exact: true });
    await group.getByText('从会议纪要拆分待办').click();
    await group.getByRole('button', { name: '载入示例纪要' }).click();
    const minutes = await group.getByLabel('会议纪要').inputValue();
    const splitPromise = page.waitForResponse(r => r.url() === api + '/v1/harness/minutes/split', {timeout: 95000});
    await group.getByRole('button', {name:'拆分待办', exact:true}).click();
    const splitResponse = await splitPromise, split = await splitResponse.json();
    result.split = {source: sha(minutes), method: split.method, count: split.todos?.length,
      startsBeforeConfirm: writes.filter(s => s.endsWith('/runs')).length};
    if (result.split.startsBeforeConfirm || !split.is_multi || split.todos.length !== 3) throw Error('split contract');
    const covered = new Set();
    for (const [i, todo] of split.todos.entries()) {
      const row = group.locator('#todo-' + i);
      const input = await row.inputValue();
      const targets = cases.filter(c => input.includes(c.file) || todo.source_quote?.includes(c.file));
      if (targets.length !== 1 || covered.has(targets[0].id)) throw Error('missing, duplicated or mixed task');
      const c = targets[0];
      covered.add(c.id);
      const source = minutes.split('\n').find(line => /^\d+\./.test(line) && line.includes(c.file));
      if (!source) throw Error('source fixture mismatch');
      const missing = [c.file, ...c.checks].filter(k => !input.includes(k));
      const grounded = Boolean(todo.source_quote?.trim() && source.includes(todo.source_quote.trim()));
      // Preserve the public original instruction verbatim, not a guessed paraphrase.
      const confirmed = missing.length || !grounded ? source.replace(/^\d+\.\s*/, '') : input;
      if (confirmed !== input) await row.fill(confirmed);
      if (!todo.source_quote?.trim()) {
        await row.locator('..').getByText('未定位到原句 · 查看纪要').click();
        await row.locator('..').getByRole('radio',{name:source.trim(),exact:true}).check();
        await row.locator('..').getByRole('button',{name:'采用所选原文并纳入'}).click();
      }
      result.items.push({case: c.id, original: input, quote: todo.source_quote, missing, grounded,
        corrected: confirmed !== input, confirmed: sha(confirmed)});
    }
    await group.getByRole('button', {name:'开始全部待办', exact:true}).click();
    await expect(group.getByRole('button',{name:'查看任务',exact:true})).toHaveCount(3,{timeout:90000});
    await Promise.all(startReceipts);
    if (accepted.length !== 3 || new Set(accepted.map(a=>a.task)).size !== 3
      || !accepted.every(a=>a.status===202 && a.id && a.task && a.readOnly && !a.simulated && a.maxCalls===8))
      throw Error('start receipts mismatch');
    const deadline = Date.now() + 660000;
    let settled = false;
    do {
      result.runs = await Promise.all(accepted.map(async a => {
        const res = await fetch(api+'/v1/harness/runs/'+a.id,{headers:{'x-user-id':owner},signal:AbortSignal.timeout(15000)});
        if (!res.ok) throw Error('snapshot HTTP '+res.status);
        const run = await res.json();
        const item = result.items.find(i=>i.confirmed===a.input);
        if (!item) throw Error('unconfirmed input started');
        const c = cases.find(x=>x.id===item.case);
        const expectedRef = catalog.get(c.file);
        const findings = run.result?.findings || [];
        const anchors = findings.flatMap(f=>f.evidence_anchors||[]);
        const next = run.rounds?.at(-1)?.next_step;
        return {case:c.id,id:a.id,task:a.task,status:run.status,phase:run.phase,version:run.version,
          calls:run.budget?.model_calls_used,route:run.topology_admission?.mode,
          workUnits:run.work_units?.length||0,workerReceipts:(run.worker_runs||[]).map(w=>({called:w.model_called,used:w.output_used})),
          plannerCalled:run.model_receipt?.called,reviewOrigins:(run.adaptive_reviews||[]).map(r=>r.origin),
          workflowCount:run.workflow?.state.agent_count,workflowDelegated:run.workflow?.state.delegated_count,
          findings:findings.length,anchors:anchors.length,
          expectedSourceFindings:findings.filter(f=>f.evidence_anchors?.some(x=>x.file_ref===expectedRef)).length,
          recovery:next?.recovery_kind||null,decision:next?.decision||null,
          validLocations:anchors.filter(x=>x.file_ref===expectedRef).map(x=>({start:x.start,end:x.end})),
          publicFindings:findings.map(f=>({title:f.title,detail:f.detail,fact:f.fact_summary,
            evidence:(f.evidence_anchors||[]).map(x=>({file_ref:x.file_ref,excerpt:x.excerpt}))}))};
      }));
      // waiting_input is a checkpoint, not completion; only settle if no worker is being admitted next.
      if (result.runs.every(r=>['completed','failed','stopped'].includes(r.status) ||
        (r.status==='waiting_input' && r.decision!=='dispatch_workers' && r.recovery))) {
        settled = true;
        break;
      }
      await sleep(1800);
    } while(Date.now()<deadline);
    result.writes = writes;
    if (!settled) errors.push('observation deadline; not all runs settled');
    if (settled && result.runs.every(r=>r.status==='completed')) {
      await expect(group.locator('.todo-total')).toHaveText('3 / 3 项已完成',{timeout:30000});
      result.visibleCounts = await group.locator('.todo-agents').allTextContents();
      result.visibleRoutes = await group.locator('.todo-receipt span:nth-child(2)').allTextContents();
    }
    console.log('batch',n,result.split.method,result.runs.map(r=>[r.case,r.status,r.calls,r.anchors]));
  } catch (e) { errors.push(String(e.message).slice(0,500)); console.log('batch',n,'failed',errors); }
  finally { await context.close(); }
  return result;
}
(async()=>{
  if (process.argv[2] === '--inspect-existing') {
    const dir = path.resolve(process.argv[3]);
    const prefix = 'demo2-live-minutes-';
    if (!path.basename(dir).startsWith(prefix)) throw Error('expected a minutes acceptance directory');
    const previousOwner = 'qa-minutes-'+path.basename(dir).slice(prefix.length);
    const rows = [];
    for (const batchId of [1, 2]) {
      const doc = JSON.parse(fs.readFileSync(path.join(dir,`batch-${batchId}.json`),'utf8'));
      for (const prior of doc.runs) {
        const res = await fetch(api+'/v1/harness/runs/'+encodeURIComponent(prior.id),{headers:{'x-user-id':previousOwner}});
        if (!res.ok) throw Error('prior snapshot HTTP '+res.status);
        const r = await res.json();
        if (r.version !== prior.version || r.task_id !== prior.task) throw Error('prior snapshot changed');
        rows.push({batchId,case:prior.case,id:prior.id,version:r.version,mode:r.topology_admission?.mode,
          plannerCalled:r.model_receipt?.called,execution:r.worker_runs.map(w=>({called:w.model_called,used:w.output_used})),
          reviews:r.adaptive_reviews.map(v=>({origin:v.origin,called:v.called,added:v.added_branch_ids.length})),
          agentCount:r.workflow?.state.agent_count,delegated:r.workflow?.state.delegated_count});
      }
    }
    fs.writeFileSync(path.join(dir,'receipt-audit-'+stamp+'.json'),JSON.stringify(rows,null,2),{flag:'wx'});
    console.log(rows.map(r=>[r.case,r.mode,r.agentCount,r.delegated]));
    return;
  }
  const catalogResponse=await fetch(api+'/v1/harness/workspace');
  if(!catalogResponse.ok)throw Error('catalog unavailable');
  const catalog=new Map((await catalogResponse.json()).folders.flatMap(f=>f.files.map(i=>[i.display_label,i.file_ref])));
  if(!cases.every(c=>catalog.has(c.file)))throw Error('expected public inputs not found');
  const browser=await chromium.launch({channel:'msedge'});
  const dir=path.resolve('outputs/research/demo2-live-minutes-'+stamp);
  fs.mkdirSync(dir,{recursive:false});
  try{for(let n=1;n<=2;n++){
    const result=await batch(browser,n,catalog);
    fs.writeFileSync(path.join(dir,'batch-'+n+'.json'),JSON.stringify(result,null,2),{flag:'wx'});
    if (result.errors.length) process.exitCode=1;
  }}finally{await browser.close();}
  console.log(dir);
})().catch(e=>{console.error(e.message);process.exitCode=1;});
