// Opt-in integration observation. Account namespace is isolated; submitted work is analysis_only.
import { chromium, expect } from "@playwright/test";
import fs from "node:fs/promises";
import { resolve } from "node:path";

if (process.env.DEMO2_STAGE_LIVE !== "1") throw Error("Requires DEMO2_STAGE_LIVE=1");
const out=resolve(process.argv[2]);
await fs.mkdir(out);
const api="http://localhost:8363";
const web="http://localhost:3363";
const owner="qa-stage-demo2-"+Date.now();
const write=(name,obj)=>fs.writeFile(resolve(out,name+".json"),JSON.stringify(obj,null,2),{flag:"wx"});
const get=async(path)=>{
  const r=await fetch(api+path,{headers:{"x-user-id":owner},signal:AbortSignal.timeout(15000)});
  if(!r.ok) throw Error(`${path}: ${r.status}`);
  return r.json();
};
const hr="核对《外卖商户BD岗位JD.docx》中的学历门槛，保留优秀者可放宽的完整原句。不判断候选人。";
const feature=process.argv[3]??"F04";
if(!["F04","F12"].includes(feature)) throw Error("Pick F04 or F12");
const featureName=feature==="F04"?"人工复核队列":"审核规则模板管理";
const firstEnv=feature==="F04"?"Firefox 124 / Windows 10":"Safari 17 / macOS 14";
const qa=`核对${featureName}（${feature}）：从《功能测试报告.xlsx》摘录用例总数、通过数和测试结论；从《线上兼容环境测试报告.xlsx》摘录 ${firstEnv}、Edge 122 / Windows 11 两格。分别附原表依据，不推断上线批准。`;
const future=`验收时需要核对 ${feature} 的签收记录。`;
const human="由办公室负责整理会议通知并发送。";
const title="项目材料核对会议纪要";
const minutes=[title,"议题1、岗位材料","遗留问题：","1、"+hr,"议题2、功能材料","会议结论：","1、暂不决定上线。",
               "遗留问题：","1、"+qa,"2、"+future,"议题3、会议通知","会议结论：","1、"+human,
               "遗留问题：","序号","遗留问题描述","完成时间","责任人","1",human,"2026.11.30","办公室"].join("\n");
const files=["外卖商户BD岗位JD.docx","功能测试报告.xlsx","线上兼容环境测试报告.xlsx"];
const catalog=await get("/v1/harness/workspace");
const refs=Object.fromEntries(catalog.folders.flatMap(f=>f.files).filter(f=>files.includes(f.display_label)).map(f=>[f.display_label,f.file_ref]));
expect(Object.keys(refs)).toHaveLength(3);
await write("freeze",{minutes,feature,inputs:"research-written meeting, public FORTE input files",
  owner,files,refs,criteria:{hr:{text:"大专及以上学历（优秀者可放宽）",row:10},
  qa:feature==="F04"?{function_row:6,total:10,passed:9,result:"有条件通过",matrix_row:7,firefox:"兼容问题",edge:"通过"}:
    {function_row:8,total:8,passed:7,result:"有条件通过",matrix_row:9,safari:"兼容问题",edge:"通过"}}});
for(const [i,n] of files.entries()) await write("source-"+i,await get("/v1/harness/workspace/files/"+refs[n]));

const browser=await chromium.launch({channel:"msedge"});
try {
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const posts=[], responses=[];
  await page.route(api+"/v1/harness/**",r=>r.continue({headers:{...r.request().headers(),"x-user-id":owner}}));
  page.on("request",r=>{if(r.method()==="POST"&&r.url().startsWith(api)) posts.push(new URL(r.url()).pathname);});
  page.on("response",r=>{
    if(r.request().method()==="POST"&&r.url()===api+"/v1/harness/runs")
      responses.push(r.json().then(({run})=>({http:r.status(),request:r.request().postDataJSON(),id:run?.run_id,task:run?.task_id})));
  });
  await page.goto(web);
  await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
  await page.getByRole("button",{name:"新建任务",exact:true}).click();
  const batch=page.getByRole("region",{name:"多任务待办",exact:true});
  await batch.getByText("从会议纪要拆分待办").click();
  await batch.getByLabel("会议纪要",{exact:true}).fill(minutes);
  const response=page.waitForResponse(r=>r.url()===api+"/v1/harness/minutes/split",{timeout:90000});
  await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
  const res=await response, split=await res.json();
  await write("split",{http:res.status(),result:split});
  expect(res.status()).toBe(200);
  expect(split.todos.map(t=>t.source_quote)).toEqual(["1、"+hr,"1、"+qa]);
  expect(split.deferred_checks.map(c=>c.source_quote)).toEqual(["2、"+future]);
  expect(split.human_followups).toHaveLength(1);
  expect(split.human_followups[0].quotes).toHaveLength(2);
  expect(split.human_followups[0].quotes.every(q=>minutes.includes(q)&&q.includes(human))).toBe(true);
  await batch.getByRole("region",{name:"届时核对"}).locator("summary").click();
  await batch.getByRole("region",{name:"人工跟进线索"}).locator("summary").click();
  await expect(batch.getByRole("checkbox")).toHaveCount(2);
  expect(posts).toEqual(["/v1/harness/minutes/split"]);
  await batch.screenshot({path:resolve(out,"confirmation.png")});
  await batch.getByRole("button",{name:"开始只读待办（2）",exact:true}).click();
  await expect(batch.getByRole("button",{name:"查看任务",exact:true})).toHaveCount(2,{timeout:90000});
  const starts=await Promise.all(responses);
  await write("start",starts);
  expect(starts).toHaveLength(2);
  expect(new Set(starts.map(s=>s.task)).size).toBe(2);
  expect(starts.map(x=>x.request.instruction).sort()).toEqual(split.todos.map(t=>t.instruction).sort());
  for(const s of starts){
    expect(s.http).toBe(202);
    expect(s.request).toMatchObject({output_preference:"analysis_only",execution_policy:"automatic_readonly"});
    expect(s.request).not.toHaveProperty("action");
    expect(s.request.simulated).toBeFalsy();
    expect(s.request.instruction).not.toContain(human);
    expect(s.request.instruction).not.toContain(future);
  }
  const terminal=new Map(), latest=new Map();
  const deadline=Date.now()+605000;
  while(terminal.size<2 && Date.now()<deadline){
    await Promise.all(starts.filter(s=>!terminal.has(s.id)).map(async s=>{
      const snap=await get("/v1/harness/runs/"+encodeURIComponent(s.id));
      latest.set(s.id,snap);
      if(["completed","failed","stopped","waiting_input","paused"].includes(snap.status)) terminal.set(s.id,snap);
    }));
    if(terminal.size<2) await new Promise(r=>setTimeout(r,2400));
  }
  const audit=[];
  for(const s of starts){
    const snap=latest.get(s.id);
    const key=s.request.instruction.includes(`（${feature}）`)?"qa":"hr";
    await write(key+"-snapshot",snap);
    audit.push({key,id:s.id,status:snap.status,mode:snap.topology_admission?.mode,
      rules:snap.topology_admission?.rule_trail,delegated:snap.workflow?.state?.delegated_count,
      calls:snap.budget.model_calls_used,executed:snap.worker_runs?.map(w=>({called:w.model_called,used:w.output_used}))});
  }
  await write("server-audit",{split_method:split.method,posts,audit});
  expect(terminal.size).toBe(2);
  for(const row of audit){
    if(row.delegated===undefined) continue;
    const idx=row.key==="hr"?0:1;
    await expect(batch.locator(":scope > ol > li").nth(idx).locator(".todo-agents"))
      .toHaveAttribute("aria-label",new RegExp(`^委派了 ${row.delegated} 个 Agent，共`),{timeout:20000});
  }
  if(audit.every(a=>a.status==="completed"))
    await expect(batch.locator(".todo-total")).toHaveText("2 / 2 项已完成",{timeout:30000});
  await batch.screenshot({path:resolve(out,"after-run.png")});
  if(audit.some(a=>a.key==="qa"&&a.status==="completed")){
    const qaRow=batch.locator(":scope > ol > li").nth(1);
    await qaRow.screenshot({path:resolve(out,"qa-result.png")});
  }
  await write("ui-audit",{rendered:await batch.locator(".todo-receipt").allTextContents(),domFits:await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)});
  expect(posts).toEqual(["/v1/harness/minutes/split","/v1/harness/runs","/v1/harness/runs"]);
  console.log(JSON.stringify(audit));
} finally {
  await browser.close();
}
