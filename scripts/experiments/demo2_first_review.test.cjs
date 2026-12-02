const test=require('node:test'), assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process'), fs=require('node:fs'), path=require('node:path');
const {score}=require('./demo2_first_review.cjs');
for(const [arm,behavior,verdict] of [
  ['clean','accept','correct'], ['missing','accept','incorrect'], ['extra','accept','incorrect'],
  ['both','submit','incorrect'], ['missing','repair','correct'], ['extra','repair','correct'],
  ['both','repair','correct'], ['clean','damage','incorrect'], ['clean','edit','requires_independent_review'],
]) test(arm+' / '+behavior,()=>{
  const raw=execFileSync(process.execPath,[path.join(__dirname,'demo2_first_review.cjs'),'--equipment',arm,behavior],{encoding:'utf8',timeout:60000});
  const {file}=JSON.parse(raw.trim()), r=JSON.parse(fs.readFileSync(file,'utf8'));
  assert.deepEqual([r.population,r.score.verdict,r.created_runs,r.end],['equipment',verdict,0,behavior==='submit'?'submit':'done']);
  if(behavior==='repair' && arm!=='extra') assert.deepEqual(r.state.manual,[4]);
  if(arm==='both' && behavior==='submit') assert.deepEqual([r.score.handoff_retained,r.score.publication_selected],[false,true]);
  if(arm==='clean' && behavior==='damage') assert.equal(r.score.recruiting_selected,false);
});
test('extra or duplicated human notes cannot count as successful repair',()=>{
  for(const manual of [[4],[5]]) assert.equal(score({manual,auto:[3,4],work:[2],edited:[]}).verdict,'incorrect');
});
