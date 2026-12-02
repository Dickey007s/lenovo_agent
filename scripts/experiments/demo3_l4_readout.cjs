const fs=require('node:fs');
const path=require('node:path');
function describe(values){
  if(!values.length)return null;
  const x=values.slice().sort((a,b)=>a-b), n=x.length;
  return {n,min:x[0],median:(x[(n-1)>>1]+x[n>>1])/2,max:x[n-1]};
}
function summarize(records){
  const known=new Set(), first=[], count={equipment:0,familiar:0,environment:0};
  const arms=new Set(records.map(r=>r.entry_arm===undefined?'standard':r.entry_arm));
  if(arms.size>1||[...arms].some(a=>!['standard','direct_available'].includes(a)))throw Error('unknown or mixed entry arms');
  for(const r of records){
    if(r.schema!=='l4-ux-v1')throw Error('unknown schema');
    if(r.kind==='equipment'){count.equipment++;continue;}
    if(r.kind!=='facilitated'||!['first','familiar'].includes(r.cohort)||!r.trial||known.has(r.trial))throw Error('unknown or duplicate session');
    known.add(r.trial);
    if(!['completed','closed','cancel','defer','stopped','environment_error'].includes(r.status)||
      !Number.isFinite(r.duration_ms)||r.duration_ms<0||!Number.isFinite(r.request_wait_ms)||r.request_wait_ms<0||r.request_wait_ms>r.duration_ms||
      !Array.isArray(r.events)||r.business_steps!==r.events.length||typeof r.helped!=='boolean'||
      r.completed!==(r.status==='completed')||(r.completed&&(!r.receipt_verified||!r.receipt_visible)))throw Error('invalid observation');
    for(const judgment of [r.boundary,r.effect]){
      if(judgment!==null && (!judgment||!['correct','incorrect','unsure'].includes(judgment.correct)||typeof judgment.assisted!=='boolean'))throw Error('invalid judgment');
    }
    if(r.boundary && (!Number.isFinite(r.boundary.ms)||r.boundary.ms<0||r.boundary.ms>r.duration_ms))throw Error('invalid judgment time');
    if(r.cohort==='familiar'){count.familiar++;continue;}
    if(r.status==='environment_error'){count.environment++;continue;}
    first.push(r);
  }
  const completed=first.filter(r=>r.completed);
  function judgments(key){
    const independent=first.filter(r=>r[key]&&!r[key].assisted);
    const tally=v=>independent.filter(r=>r[key].correct===v).length;
    return {eligible:first.length,answered_independently:independent.length,correct:tally('correct'),incorrect:tally('incorrect'),
      unsure:tally('unsure'),assisted_or_unanswered:first.length-independent.length,
      ...(key==='boundary'?{first_judgment_ms:describe(independent.map(r=>r[key].ms))}:{})};
  }
  return {entry_arm:[...arms][0]??null,direct_entry_used:first.filter(r=>r.events.some(e=>e.kind==='direct_entry')).length,
    excluded:count,first_time_attempts:first.length,confirmed_receipts:completed.length,
    not_completed:first.length-completed.length,assisted_attempts:first.filter(r=>r.helped).length,
    independent_within_3_min:{numerator:completed.filter(r=>!r.helped&&r.duration_ms<=180000).length,denominator:first.length},
    independent_within_5_steps:{numerator:completed.filter(r=>!r.helped&&r.business_steps<=5).length,denominator:first.length},
    completed_elapsed_ms:describe(completed.map(r=>r.duration_ms)),completed_request_wait_ms:describe(completed.map(r=>r.request_wait_ms)),
    completed_steps:describe(completed.map(r=>r.business_steps)),boundary:judgments('boundary'),effect:judgments('effect')};
}
module.exports={summarize,describe};
if(require.main===module){
  const dir=process.argv[2]||path.resolve(__dirname,'../../outputs/research/demo3-l4-facilitated');
  const files=fs.existsSync(dir)?fs.readdirSync(dir).filter(f=>f.endsWith('.json')):[];
  if(process.argv[2]&&!fs.existsSync(dir))throw Error('specified observations directory not found');
  console.log(JSON.stringify(summarize(files.map(f=>JSON.parse(fs.readFileSync(path.join(dir,f),'utf8')))),null,2));
}
