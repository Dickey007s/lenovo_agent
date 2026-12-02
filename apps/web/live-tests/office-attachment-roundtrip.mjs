// Real local workbench, with a dedicated owner. Only the designated read-only candidate is submitted.
import { chromium, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import { resolve } from "node:path";

const web = "http://localhost:3363";
const api = "http://localhost:8363";
if (process.env.DEMO2_OFFICE_LIVE !== "1") throw Error("Requires DEMO2_OFFICE_LIVE=1");
const out = resolve(process.argv[2]);
await fs.mkdir(out);
const owner = "qa-attachment-" + Date.now();
const record = (name,value) => fs.writeFile(resolve(out,name+".json"),JSON.stringify(value,null,2),{flag:"wx"});
const digest = value => createHash("sha256").update(value).digest("hex");
const functional = "功能测试报告.xlsx";
const matrix = "线上兼容环境测试报告.xlsx";
const q = "核对人工复核队列（F04）：从《功能测试报告.xlsx》摘录用例总数、通过数和功能测试结论；从《线上兼容环境测试报告.xlsx》摘录 Firefox 124 / Windows 10、Edge 122 / Windows 11 两格的结果。分别附行列依据，不推断上线批准。";
const extra = "摘录《功能测试报告.xlsx》里审核规则模板管理（F12）的功能测试结论。";
const later = "验收时需要核对人工复核队列（F04）的签收记录。";
const minutes = ["发布前资料核对会议纪要","议题1、人工复核队列材料","会议结论：","1、暂不决定上线。","遗留问题：","1、"+q,"2、"+later,
  "议题2、模板材料","遗留问题：","1、"+extra].join("\n");
await record("freeze",{syntheticMinutes:true,minutes,
  needs:[functional,matrix],onlyStart:q,manualTruth:{functional:{row:6,total:10,passed:9,result:"有条件通过"},
    compatibility:{row:7,firefox:{column:"I",result:"兼容问题"},edge:{column:"H",result:"通过"}}},
  releaseDecision:"not requested",review:"public workbook demo inputs, not actual company approvals"});
const get = async path => {
  const r=await fetch(api+path,{headers:{"x-user-id":owner},signal:AbortSignal.timeout(15000)});
  if (!r.ok) throw Error(path+" HTTP "+r.status);
  return r.json();
};
const workspace=await get("/v1/harness/workspace");
const refs=Object.fromEntries(workspace.folders.flatMap(f=>f.files).filter(f=>[functional,matrix].includes(f.display_label))
  .map(f=>[f.display_label,f.file_ref]));
expect(Object.keys(refs)).toHaveLength(2);
for(const [name,ref] of Object.entries(refs))
  await record(name===functional?"functional-preview":"matrix-preview",await get("/v1/harness/workspace/files/"+ref));
const browser=await chromium.launch({channel:"msedge"});
try {
  const page=await browser.newPage({viewport:{width:1440,height:1000}});
  const writes=[];
  await page.route(api+"/v1/harness/**",r=>r.continue({headers:{...r.request().headers(),"x-user-id":owner}}));
  page.on("request",r=>{if(r.method()==="POST"&&r.url().startsWith(api)) writes.push(new URL(r.url()).pathname);});
  await page.goto(web);
  await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
  await page.getByRole("button",{name:"新建任务",exact:true}).click();
  const batch=page.getByRole("region",{name:"多任务待办",exact:true});
  await batch.getByText("从会议纪要拆分待办").click();
  await batch.getByLabel("会议纪要",{exact:true}).fill(minutes);
  const splitResult=page.waitForResponse(r=>r.url()===api+"/v1/harness/minutes/split",{timeout:90000});
  await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
  const split=await splitResult;
  const body=await split.json();
  await record("split",{http:split.status(),data:body});
  expect(body.method).toBe("model");
  expect(body.todos.map(t=>t.source_quote)).toEqual(["1、"+q,"1、"+extra]);
  expect(body.deferred_checks.map(t=>t.source_quote)).toEqual(["2、"+later]);
  await batch.getByRole("checkbox",{name:"纳入待办 2"}).uncheck();
  const held=batch.getByRole("region",{name:"届时核对"});
  await held.locator("summary").click();
  await expect(held.locator("blockquote")).toHaveText("2、"+later);
  await batch.screenshot({path:resolve(out,"confirmation.png")});
  expect(writes).toEqual(["/v1/harness/minutes/split"]);
  const started=page.waitForResponse(r=>r.url()===api+"/v1/harness/runs"&&r.request().method()==="POST",{timeout:40000});
  await batch.getByRole("button",{name:"开始所选待办（1）",exact:true}).click();
  const sr=await started;
  const request=sr.request().postDataJSON();
  const {run: initial}=await sr.json();
  await record("start",{http:sr.status(),request,run_id:initial?.run_id,task_id:initial?.task_id});
  expect(sr.status()).toBe(202);
  expect(request.instruction).toBe(body.todos[0].instruction);
  expect(request.output_preference).toBe("analysis_only");
  expect(request.execution_policy).toBe("automatic_readonly");
  expect(request).not.toHaveProperty("action");
  expect(request.simulated).toBeFalsy();
  let r, settled=false;
  const deadline=Date.now()+620000;
  while(Date.now()<deadline){
    r=await get("/v1/harness/runs/"+initial.run_id);
    const last=r.rounds?.at(-1)?.next_step;
    if (["completed","failed","stopped"].includes(r.status) || 
        (r.status==="waiting_input" && last?.decision!=="dispatch_workers")) {
      settled=true;
      break;
    }
    await new Promise(res=>setTimeout(res,2300));
  }
  await record("terminal",r);
  expect(settled).toBe(true);
  await expect(batch.getByRole("button",{name:"查看任务",exact:true})).toHaveCount(1);
  await expect(batch.locator(".todo-agents")).toHaveAttribute("aria-label",
    `委派了 ${r.workflow.state.delegated_count} 个 Agent，共 ${r.workflow.state.agent_count} 个`,{timeout:20000});
  if (r.status==="completed") await expect(batch.locator(".todo-total")).toHaveText("1 / 1 项已完成",{timeout:30000});
  const route = {adaptive_readonly_workers:"允许只读委派",fixed_workflow:"固定流程",single_controller:"单主控"}[r.topology_admission?.mode];
  if(route) await expect(batch.locator(".todo-receipt").getByText("分工："+route,{exact:true})).toBeVisible();
  await batch.screenshot({path:resolve(out,"outcome.png")});
  await record("check",{status:r.status,route:r.topology_admission?.mode,delegated:r.workflow.state.delegated_count,
    calls:r.budget.model_calls_used,writes,source_refs:refs,start_sha:digest(request.instruction),
    visible_routes:await batch.locator(".todo-receipt").allTextContents()});
  console.log(r.status,r.topology_admission?.mode,r.workflow.state.delegated_count,r.budget.model_calls_used);
  expect(writes.filter(s=>s.endsWith("/runs"))).toHaveLength(1);
} finally {
  await browser.close();
}
