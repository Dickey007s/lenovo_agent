const {test}=require('node:test');
const assert=require('node:assert/strict');
const example=require('../../apps/web/app/office-action-examples.json').find(e=>e.level==='L4');
const {classifyStart,duration,finishState}=require('./demo3_l4_session.cjs');
const {summarize}=require('./demo3_l4_readout.cjs');
const row=()=>({schema:'l4-ux-v1',trial:'fixture',cohort:'first',kind:'facilitated',completed:true,helped:false,
  status:'completed',duration_ms:45000,request_wait_ms:150,business_steps:6,events:Array(6).fill({kind:'button'}),
  boundary:{ms:1200,correct:'correct',assisted:false},effect:{correct:'incorrect',assisted:false},receipt_visible:true,receipt_verified:true});
test('only the frozen action can pass; free text and normal tasks cannot go to the API',()=>{
  const p={action:example.input,instruction:'办理事项：'+example.input.title,idempotency_key:'x'};
  assert.ok(classifyStart(p));
  for(const p2 of [{instruction:'hello'}, {...p,action:{...p.action,content:'private'}},{...p,extra:'new'},
                   {...p,action:{...p.action,operation:'create_task'}}])assert.ok(!classifyStart(p2));
});
test('HTTP overlap is counted once and clipped to the observation window',()=>{
  assert.equal(duration([[1,10],[8,22],[2,4],[30,40],[42,null]],3,35),24);
  assert.equal(duration([],null,50),null);
});
test('equipment and non-novices cannot produce a human pass rate',()=>{
  assert.deepEqual(finishState('stopped',true,true,false),{completed:true,status:'completed',end_reason:'stopped'});
  assert.equal(finishState('closed',true,false,false).completed,false);
  const s=summarize([{...row(),kind:'equipment'},{...row(),cohort:'familiar'}]);
  assert.equal(s.first_time_attempts,0);assert.equal(s.completed_elapsed_ms,null);
  assert.deepEqual(s.independent_within_3_min,{numerator:0,denominator:0});
});
test('assisted, unfinished, and not answered remain visible; infrastructure failure separate',()=>{
  const s=summarize([row(),{...row(),trial:'b',completed:false,status:'defer',boundary:null,effect:null},
    {...row(),trial:'c',helped:true,duration_ms:210000,boundary:{ms:5000,correct:'correct',assisted:true}},
    {...row(),trial:'d',completed:false,status:'environment_error'}]);
  assert.equal(s.independent_within_3_min.numerator,1);assert.equal(s.independent_within_3_min.denominator,3);
  assert.equal(s.independent_within_5_steps.numerator,0);assert.equal(s.not_completed,1);assert.equal(s.excluded.environment,1);
  assert.equal(s.boundary.assisted_or_unanswered,2);assert.equal(s.boundary.first_judgment_ms.median,1200);
});
test('duplicated observations and unverified completion cannot inflate a readout',()=>{
  assert.throws(()=>summarize([row(),row()]));
  for(const patch of [{receipt_visible:false},{receipt_verified:false},{request_wait_ms:50000},{status:'cancel'},
                      {boundary:{ms:-1,correct:'correct',assisted:false}}]){
    assert.throws(()=>summarize([{...row(),...patch}]));
  }
});
test('do not pool historical standard observations with the optional direct entry',()=>{
  const direct={...row(),trial:'direct',entry_arm:'direct_available'};
  assert.throws(()=>summarize([row(),direct]),/mixed/);
  assert.equal(summarize([row()]).entry_arm,'standard');
  assert.equal(summarize([direct]).direct_entry_used,0);
  assert.equal(summarize([{...direct,events:[{kind:'direct_entry'},...direct.events.slice(1)]}]).direct_entry_used,1);
});
