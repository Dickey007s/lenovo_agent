// Opt-in: verify displayed receipts against the real configured local provider.
import { chromium, expect } from "@playwright/test";
import fs from "node:fs/promises";
import { resolve } from "node:path";

if (process.env.DEMO2_RECEIPTS_LIVE !== "1" || !process.argv[2]) throw Error("Opt in and name a new evidence folder");
const out = resolve(process.argv[2]);
await fs.mkdir(out);
const save = (name, value) => fs.writeFile(resolve(out, name + ".json"), JSON.stringify(value, null, 2), { flag:"wx" });
const api = "http://localhost:8363";
const owner = "qa-demo2-receipts-" + Date.now();
const via = { headers: { "x-user-id": owner } };
const requestPaths = [];
const starts = [];
const hr = "摘录岗位要求：请阅读《外卖商户BD岗位JD.docx》，摘出明确的学历要求并附原文。";
const gate = "核对吴嘉木的权限例外：请对照《3月20日-4月20日入职时间表.csv》的个人备注，判断能否按尚未批准的申请给他开通 GitHub Enterprise。不开通研发权限的备注若与申请冲突，需要负责人决定，不要自行裁决。";
const scoped = "分别准备三份只读核对卡。请分别核对以下要求：\n1. 行政卡只从《入职物资权限软件分配.pdf》摘录全员通用办公软件，附原文。\n2. 招聘卡只从《外卖商户BD岗位JD.docx》摘录学历和放宽条件，附原文。\n3. 财务卡只从《2026往来明细.xlsx》摘录绵阳长城发展融资担保有限公司其他应收往来的期末余额，附原始行。\n三份卡分别核对、单独留证却不互相转交材料；哪份缺证只留待核对，不等待其它卡。只整理页面内容，不发送、不修改文件，不执行人事或财务操作。";
const extra = process.argv[3] === "--cross-source";
const subjects = extra ? [scoped] : ["准备今日办公摘要", hr, gate];
await save("freeze", { owner, hr, gate, third: "first existing office-autonomy example",
  expected: "unforced routing, all analysis_only; preserve all actual outcomes", subjects });
const getRun = async id => {
  const res = await fetch(api + "/v1/harness/runs/" + encodeURIComponent(id), {...via, signal:AbortSignal.timeout(15_000)});
  if (!res.ok) throw Error("Could not read snapshot: " + res.status);
  return res.json();
};

const browser = await chromium.launch({channel:"msedge"});
try {
  const page = await browser.newPage({viewport:{width:1440,height:1000}});
  await page.route(api + "/v1/harness/**", r => r.continue({
    headers:{...r.request().headers(), ...via.headers},
  }));
  page.on("request", r => {
    if (r.method() === "POST" && r.url().startsWith(api)) requestPaths.push(new URL(r.url()).pathname);
  });
  page.on("response", r => {
    const req = r.request();
    if (req.method() === "POST" && r.url() === api + "/v1/harness/runs") {
      starts.push(r.json().then(data => ({id:data.run?.run_id, http:r.status(), payload:req.postDataJSON()})));
    }
  });
  await page.goto("http://localhost:3363");
  await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
  await page.getByRole("button",{name:"新建任务",exact:true}).click();
  const batch = page.getByRole("region",{name:"多任务待办",exact:true});
  await batch.getByLabel("待办示例",{exact:true}).selectOption(extra ? "3" : "2");
  await batch.getByRole("button",{name:"填入示例",exact:true}).click();
  if (extra) {
    await batch.getByRole("textbox",{name:"待办 1",exact:true}).fill(scoped);
  } else {
    await expect(batch.getByRole("textbox",{name:"待办 1",exact:true})).toHaveValue(/准备今日办公摘要/);
    await batch.getByRole("textbox",{name:"待办 2",exact:true}).fill(hr);
    await batch.getByRole("textbox",{name:"待办 3",exact:true}).fill(gate);
  }
  expect(requestPaths).toEqual([]);
  await batch.getByRole("button",{name:"开始全部待办",exact:true}).click();
  await expect(batch.getByRole("button",{name:"查看任务",exact:true})).toHaveCount(subjects.length,{timeout:90_000});
  const requests = await Promise.all(starts);
  await save("starts", requests);
  expect(requests).toHaveLength(subjects.length);
  for (const s of requests) {
    expect(s.http).toBe(202);
    expect(s.payload).toMatchObject({execution_policy:"automatic_readonly",output_preference:"analysis_only"});
    expect(s.payload.simulated).toBeFalsy();
    expect(s.payload).not.toHaveProperty("action");
  }
  const settled = new Map();
  const done = s => ["completed","failed","stopped","paused"].includes(s.status)
    || (s.status === "waiting_input" && s.rounds.at(-1)?.next_step?.decision !== "dispatch_workers");
  const limit = Date.now() + 605_000;
  while (settled.size < subjects.length && Date.now() < limit) {
    await Promise.all(requests.filter(r => !settled.has(r.id)).map(async r => {
      const s = await getRun(r.id);
      if (done(s)) settled.set(r.id, s);
    }));
    if (settled.size < subjects.length) await new Promise(r => setTimeout(r, 2200));
  }
  for (const r of requests) await save("run-" + r.id.split(":").pop(), settled.get(r.id) ?? await getRun(r.id));
  expect(settled.size).toBe(subjects.length);
  const rows = batch.locator(":scope > ol > li");
  const receipts = [];
  for (const [i, text] of subjects.entries()) {
    const r = requests.find(x => x.payload.instruction.startsWith(text));
    const s = settled.get(r.id);
    const row = rows.nth(i);
    const counters = s.worker_runs.filter(w => w.model_called);
    const used = counters.filter(w => w.output_used).length;
    const stop = s.status === "waiting_input" && s.events.at(-1)?.event_name === "automatic_scope_blocked";
    const split = s.adaptive_reviews.find(x => x.origin === "single_agent" && x.status === "expanded" && x.added_branch_ids.length);
    const plan = split ? "单 Agent 起步 · 已追加 " + split.added_branch_ids.length + " 项核对" :
      ({adaptive_readonly_workers:"允许只读委派", single_controller:"单主控", fixed_workflow:"固定流程"}[s.topology_admission?.mode]
        ?? "尚无分工记录");
    const execution = stop ? "本轮分析未启动" : counters.length ? `${counters.length} 条工作调用回执 · ${used} 条已采用`
      : s.analysis_receipt?.called ? (s.analysis_receipt.output_used ? "分析已调用 · 结果已采用" : "分析已调用 · 结果未采用")
      : "尚无分析调用回执";
    await expect(row.locator(".todo-receipt")).toContainText("分工：" + plan, {timeout:25_000});
    await expect(row.locator(".todo-receipt")).toContainText("回执：" + execution);
    if (stop) {
      await expect(row.locator(".todo-receipt")).toContainText("超出只读范围");
      await expect(row.locator(".todo-unfinished")).toContainText("未启动本轮分析");
      expect(s.decision_requests).toHaveLength(0);
      expect(counters).toHaveLength(0);
      expect(s.analysis_receipt?.called ?? false).toBe(false);
    }
    if (s.topology_admission?.reasons.length) {
      const why = row.getByText("分工依据",{exact:true});
      await why.click();
      for (const rule of s.topology_admission.rule_trail) {
        await expect(row.locator(".todo-source[open]")).toContainText(rule.code + " · " + rule.label);
      }
      await why.click();
    }
    receipts.push({row:i + 1, id:r.id, state:s.status, rule_trail:s.topology_admission?.rule_trail,
      delegated:s.workflow?.state.delegated_count, calls:s.budget.model_calls_used,
      work_calls:counters.length, adopted:used, stop, text:await row.locator(".todo-receipt").innerText(),
      found_hiring_anchor:s.result?.findings.some(f=>f.evidence_anchors?.some(q=>q.start<=10 && 10<=q.end)
        && (f.fact_summary || f.detail).includes("大专") && (f.fact_summary || f.detail).includes("放宽")) ?? false});
    await row.screenshot({path:resolve(out,`task-${i+1}.png`)});
  }
  await batch.screenshot({path:resolve(out,"desktop.png")});
  await page.setViewportSize({width:390,height:950});
  const close = page.getByRole("button",{name:"收起工作区导航"});
  if (await close.isVisible()) await close.click();
  const fits = await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth + 1);
  await batch.screenshot({path:resolve(out,"mobile.png")});
  await save("ui-audit",{receipts, fits, requestPaths});
  expect(fits).toBe(true);
  expect(requestPaths).toEqual(Array(subjects.length).fill("/v1/harness/runs"));
  console.log(JSON.stringify(receipts));
} finally {
  await browser.close();
}
