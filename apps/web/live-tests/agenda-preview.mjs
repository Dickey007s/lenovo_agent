// Opt-in probe of the already-running loopback preview; deliberately never presses Start.
import fs from "node:fs/promises";
import { resolve } from "node:path";
import { chromium, expect } from "@playwright/test";

if (process.env.DEMO2_AGENDA_LIVE !== "1") throw Error("Requires DEMO2_AGENDA_LIVE=1");
const [mode,out] = process.argv.slice(2);
if (!["now","later","handoff"].includes(mode) || !out) throw Error("Specify now, later or handoff and a fresh output directory");
await fs.mkdir(resolve(out));
const chunks = [];
for await (const buf of process.stdin) chunks.push(buf);
const minutes = Buffer.concat(chunks).toString("utf8").trim();
const mobile=mode==="later";
const browser=await chromium.launch({channel:"msedge"});
try {
  const page=await browser.newPage({viewport:{width:mobile?390:1440,height:mobile?844:1000}});
  const starts=[];
  page.on("request",r=>{if(r.method()==="POST" && r.url().endsWith("/runs")) starts.push(r.url());});
  await page.goto("http://localhost:3363");
  if(mobile) await page.getByRole("button",{name:"展开工作区导航"}).click();
  await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
  if(mobile) await page.getByRole("button",{name:"展开工作区导航"}).click();
  await page.getByRole("button",{name:"新建任务",exact:true}).click();
  const close=page.getByRole("button",{name:"收起工作区导航"});
  if(mobile && await close.isVisible()) await close.click();
  const batch=page.getByRole("region",{name:"多任务待办",exact:true});
  await batch.getByText("从会议纪要拆分待办").click();
  await batch.getByLabel("会议纪要",{exact:true}).fill(minutes);
  const response=page.waitForResponse(r=>r.url().endsWith("/minutes/split"),{timeout:90000});
  await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
  const res=await response;
  const body=await res.json();
  const outcome={status:res.status(),method:body.method,current:body.todos?.map(t=>t.source_quote),
    later:body.deferred_checks, human:body.human_followups,width:mobile?390:1440};
  await fs.writeFile(resolve(out,"response.json"),JSON.stringify(outcome,null,2),{flag:"wx"});
  expect(res.ok()).toBe(true);
  expect(outcome.method).toBe(mode==="handoff"?"rules":"model");
  await expect(batch.getByRole("checkbox")).toHaveCount(mode==="now"?4:0);
  if(mode==="handoff"){
    const notes=batch.getByRole("region",{name:"人工跟进线索"});
    await expect(notes.getByRole("heading")).toHaveText("留给人跟进 · 2 项");
    await notes.locator("summary").first().click();
    await expect(notes.locator("blockquote")).toHaveCount(3);
    await expect(notes.locator("blockquote").nth(0)).toContainText("Toolset");
    await expect(notes.locator("blockquote").nth(1)).toContainText("2021.04.28");
    await expect(batch.getByRole("button",{name:/^开始.*待办/})).toHaveCount(0);
  } else if(mobile){
    const held=batch.getByRole("region",{name:"届时核对"});
    await expect(held.locator("summary")).toHaveCount(2);
    await held.locator("summary").first().click();
    await expect(held.locator("blockquote").first()).toBeVisible();
    await expect(batch.getByRole("button",{name:/^开始.*待办/})).toHaveCount(0);
  } else {
    await expect(batch.getByRole("button",{name:/^开始.*待办/})).toBeVisible();
  }
  const fits=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1);
  await batch.screenshot({path:resolve(out,"confirmation.png")});
  await fs.writeFile(resolve(out,"checks.json"),JSON.stringify({fits,starts:starts.length}),{flag:"wx"});
  expect(fits).toBe(true);
  expect(starts).toHaveLength(0);
} finally {
  await browser.close();
}
