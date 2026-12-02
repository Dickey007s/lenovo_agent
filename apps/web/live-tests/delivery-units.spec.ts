import { expect, test } from "@playwright/test";
import fs from "node:fs/promises";
import spec from "../../../scripts/experiments/demo2_delivery_groups.json";

for (const kind of ["grouped", "separate", "unresolved"] as const) {
  test("confirmed delivery boundary: " + kind, async ({page}, info) => {
    const layout = kind === "separate" ? kind : "grouped";
    const small = kind === "separate";
    await page.setViewportSize({width:small ? 390 : 1440,height:1000});
    if (kind === "unresolved") await page.addInitScript(()=>localStorage.setItem("office-agent-demo-simulated","1"));
    const starts: {instruction:string;execution_policy:string;output_preference:string;simulated?:boolean;action?:unknown}[] = [];
    page.on("request", r => { if(r.method()==="POST" && r.url().endsWith("/v1/harness/runs")) starts.push(r.postDataJSON()); });
    await page.goto("/");
    if (small) await page.getByRole("button",{name:"展开工作区导航"}).click();
    await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
    if (small) await page.getByRole("button",{name:"展开工作区导航"}).click();
    await page.getByRole("button",{name:"新建任务",exact:true}).click();
    const close = page.getByRole("button",{name:"收起工作区导航"});
    if (small && await close.isVisible()) await close.click();
    const batch=page.getByRole("region",{name:"多任务待办",exact:true});
    await batch.getByText("从会议纪要拆分待办",{exact:true}).click();
    const minutes=["周会交接记录",...spec.clauses.map(c=>c.text), spec[layout].closing].join("\n");
    const input=batch.getByLabel("会议纪要",{exact:true});
    await input.fill(minutes);
    const responsePromise=page.waitForResponse(r=>r.url().endsWith("/v1/harness/minutes/split"),{timeout:100_000});
    await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
    const response=await responsePromise;
    const split=await response.json();
    const record=(file:string,obj:unknown)=>fs.writeFile(info.outputPath(file),JSON.stringify(obj,null,2),{flag:"wx"});
    await record("split.json",{status:response.status(),body:split});
    expect(starts).toHaveLength(0);
    if (kind==="unresolved") {
      expect(response.status()).toBe(422);
      await expect(batch.getByText(split.detail,{exact:true})).toBeVisible();
      await expect(input).toHaveValue(minutes);
      await expect(batch.getByRole("checkbox",{name:/纳入待办/})).toHaveCount(0);
      await expect(batch.getByRole("button",{name:/^开始.*待办/})).toBeDisabled();
      await batch.screenshot({path:info.outputPath("unresolved.png")});
      await record("checks.json",{mode:"rules",starts:starts.length,retained:true}); return;
    }
    expect(response.status()).toBe(200);
    expect(split.method).toBe("model");
    expect(split.human_followups??[]).toHaveLength(0);
    const checks=batch.getByRole("checkbox",{name:/纳入待办/});
    await expect(checks).toHaveCount(spec[layout].groups.length);
    const sigs:number[][]=[], drafts:string[]=[];
    for (let i=0;i<split.todos.length;i++) {
      const draft=await batch.locator("#todo-"+i).inputValue();
      expect(draft).toBe(split.todos[i].instruction);
      expect(split.todos[i].source_quote.trim()).not.toBe("");
      expect(minutes).toContain(split.todos[i].source_quote);
      await expect(checks.nth(i)).toBeChecked();
      const sig=spec.clauses.flatMap((c,n)=>c.files.every(f=>draft.includes(f))?[n]:[]);
      for (const n of sig) for(const token of spec.clauses[n].scope) expect(draft).toContain(token);
      sigs.push(sig); drafts.push(draft);
    }
    expect(sigs.map(x=>x.join(",")).sort()).toEqual(spec[layout].groups.map(x=>x.join(",")).sort());
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
    await batch.screenshot({path:info.outputPath("confirmation.png")});
    if (kind==="separate") {
      await expect(batch.getByText(/^合交范围 ·/)).toHaveCount(0);
      await record("checks.json",{mode:split.method,sigs,starts:starts.length,viewport:390}); return;
    }
    const keep=sigs.findIndex(s=>s.length===3);
    const row=batch.locator(":scope > ol > li").nth(keep);
    await row.getByText("合交范围 · 3 项",{exact:true}).click();
    await expect(row.locator("blockquote")).toHaveText(split.todos[keep].source_quote);
    const members=row.getByRole("list",{name:"拆分时的成员原句"}).getByRole("listitem");
    await expect(members).toHaveText(spec.clauses.slice(0,3).map(c=>c.text));
    const draft=row.getByRole("textbox");
    await draft.fill(drafts[keep]+"\n仅供内部核对。");
    await expect(row.getByText("已编辑 · 原纪要合交范围 · 3 项",{exact:true})).toBeVisible();
    await draft.fill(drafts[keep]);
    await expect(row.getByText("合交范围 · 3 项",{exact:true})).toBeVisible();
    await checks.nth(1-keep).uncheck();
    await batch.screenshot({path:info.outputPath("grouped-sources.png")});
    expect(starts).toHaveLength(0);
    const accepted=page.waitForResponse(r=>r.url().endsWith("/v1/harness/runs")&&r.request().method()==="POST");
    await batch.getByRole("button",{name:"开始所选待办（1）",exact:true}).click();
    const res=await accepted;
    expect(res.status()).toBe(202);
    const {run}=await res.json();
    await expect(batch.getByRole("button",{name:"查看任务",exact:true})).toHaveCount(1);
    const runUrl="http://localhost:8050/v1/harness/runs/"+run.run_id;
    const owner=await res.request().headerValue("x-user-id");
    let snapshot=run;
    await expect.poll(async()=>{
      const observed=await page.request.get(runUrl,{headers:owner ? {"x-user-id":owner} : {}});
      if(!observed.ok()) return "unavailable";
      snapshot=await observed.json();
      return ["completed","failed","stopped"].includes(snapshot.status) ||
        (snapshot.status==="waiting_input" && snapshot.rounds?.at(-1)?.next_step?.recovery_kind) ? "settled" : "running";
    },{timeout:150_000,intervals:[1000,2000]}).toBe("settled");
    expect(starts).toHaveLength(1);
    expect(starts[0]).toMatchObject({instruction:drafts[keep],execution_policy:"automatic_readonly",output_preference:"analysis_only"});
    expect(starts[0].simulated).toBeFalsy(); expect(starts[0].action).toBeUndefined();
    expect(starts[0]).not.toHaveProperty("member_quotes");
    expect(starts[0].instruction).not.toContain(spec.clauses[3].files[0]);
    await record("checks.json",{sigs,starts:starts.length,viewport:1440,status:snapshot.status,
      mode:snapshot.topology_admission?.mode,delegated:snapshot.workflow?.state.delegated_count,
      calls:snapshot.budget.model_calls_used,findings:(snapshot.result?.findings??[]).map((f:{fact_summary:string;evidence_anchors:{file_ref:string;start:number;end:number}[]})=>({fact:f.fact_summary,
        anchors:f.evidence_anchors.map(a=>({ref:a.file_ref,start:a.start,end:a.end}))}))});
    await batch.screenshot({path:info.outputPath("selected-run.png")});
  });
}
