// Read the historic wrong finding and the live public preview; never start a new run.
const {chromium, expect} = require('../../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

async function main() {
  const [archive, web, api] = process.argv.slice(2);
  const origin = new URL(api).origin;
  const name = path.basename(path.resolve(archive));
  if (!name.startsWith('demo2-live-minutes-')) throw Error('Expected live meeting acceptance directory');
  const owner = 'qa-minutes-' + name.slice('demo2-live-minutes-'.length);
  const prior = JSON.parse(fs.readFileSync(path.join(archive,'batch-1.json'),'utf8')).runs.find(r => r.case === 'ledger');
  const read = async endpoint => {
    const r = await fetch(origin+'/v1/harness/'+endpoint,{headers:{'x-user-id':owner},signal:AbortSignal.timeout(15000)});
    if (!r.ok) throw Error('Read failed: '+r.status);
    return r.json();
  };
  const run = await read('runs/'+prior.id);
  if (run.version !== prior.version || run.task_id !== prior.task) throw Error('Historic snapshot changed');
  const finding = run.result.findings.find(f=>f.detail.includes('借方累计、贷方累计均为空'));
  if(!finding) throw Error('Original counterexample not present');
  const anchor=finding.evidence_anchors.find(a=>a.locator_kind==='table_rows' && a.start===a.end);
  const preview=await read('workspace/files/'+anchor.file_ref);
  const row=preview.rows.find(r=>r.row_number===anchor.start);
  const samples=preview.columns.map((label,i)=>({col:i+1,label,value:row.values[i]}))
    .filter(c=>['本期贷方','借方累计','方向'].includes(c.label));
  if(!preview.security.integrity_verified || samples.length!==4 || samples.find(c=>c.label==='本期贷方').value!==''
    || samples.find(c=>c.label==='借方累计').value!=='200000') throw Error('Expected source no longer matches');
  const dir=path.resolve('outputs/research/ledger-source-replay-'+new Date().toISOString().replace(/[:.]/g,''));
  fs.mkdirSync(dir);
  const result={priorId:prior.id,version:run.version,source:anchor.file_ref,row:anchor.start,samples,writes:[],screens:[]};
  const browser=await chromium.launch({channel:'msedge'});
  try {
    const page=await browser.newPage({viewport:{width:1440,height:950}});
    await page.route('**/v1/harness/**',route=>{
      const req=route.request();
      if(!['GET','OPTIONS'].includes(req.method())) {result.writes.push(new URL(req.url()).pathname);return route.abort();}
      if (new URL(req.url()).port!==new URL(api).port) throw Error('Wrong API port');
      return route.continue({headers:{...req.headers(),'x-user-id':owner}});
    });
    await page.addInitScript(id=>sessionStorage.setItem('office-agent:forte-public-office:active-run',id),prior.id);
    await page.goto(web);
    await expect(page.getByText(prior.publicFindings[0].title,{exact:true}).first()).toBeVisible({timeout:45000});
    await page.getByRole('navigation',{name:'工作区视图'}).getByRole('button',{name:'依据',exact:true}).click();
    await page.getByRole('button',{name:'核对这条依据',exact:true}).first().click();
    const fields=page.getByRole('dialog').locator('.anchored-row-fields');
    await fields.locator('summary').click();
    for(const s of samples) await fields.getByRole('checkbox',{name:`第 ${s.col} 列 · ${s.label}`,exact:true}).check();
    await expect(fields.locator('dd')).toHaveText(samples.map(c=>c.value || '（空白）'));
    for(const width of [1440,390]) {
      await page.setViewportSize({width,height:900});
      await fields.scrollIntoViewIfNeeded();
      if (!await fields.evaluate(el=>el.scrollWidth<=el.clientWidth)) throw Error('Overflow');
      await fields.screenshot({path:path.join(dir,`source-${width}.png`)});
      result.screens.push(width);
    }
    const final=await read('runs/'+prior.id);
    if(final.version!==run.version || result.writes.length || !final.result.findings.some(f=>f.detail===finding.detail)) throw Error('Unexpected write');
    result.unchanged=true;
  } catch(e) {result.error=e.message;process.exitCode=1;}
  finally {await browser.close();fs.writeFileSync(path.join(dir,'report.json'),JSON.stringify(result,null,2),{flag:'wx'});}
  console.log(dir,result);
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
