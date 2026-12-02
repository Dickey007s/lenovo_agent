// Opt-in observation through the Demo 1 browser, with no approval or continuation.
import { chromium, expect } from "@playwright/test";
import fs from "node:fs/promises";
import { resolve } from "node:path";

if (process.env.DEMO1_STOP_LIVE !== "1" || !process.argv[2]) throw Error("Opt in and supply a fresh directory");
const out = resolve(process.argv[2]);
await fs.mkdir(out);
const api = "http://localhost:8363";
const web = "http://localhost:3363";
const replayDir = process.argv[3] && resolve(process.argv[3]);
const save = (name, value) => fs.writeFile(resolve(out, name + ".json"), JSON.stringify(value, null, 2), {flag:"wx"});
const cases = {
  normal: {title: "按明确例外整理权限", expect: "Apply the recorded exception without an unnecessary human decision."},
  request: {title: "新人申请开通 GitHub Enterprise", expect: "Retain current rules; separate the unapproved request and its authority boundary."},
};
await save("freeze", {cases, budget: {max_rounds:2, max_model_calls:6, deadline_seconds:240},
  files: ["3月20日-4月20日入职时间表.csv", "入职物资权限软件分配.pdf"],
  replay: Boolean(replayDir), source: "Existing Demo 1 presets on the repository public FORTE workspace"});
const browser = await chromium.launch({channel:"msedge"});
try {
  const results = await Promise.allSettled(Object.entries(cases).map(async ([key, entry]) => {
    const owner = `qa-demo1-stop-${key}-${Date.now()}`;
    const readFixture = async name => JSON.parse(await fs.readFile(resolve(replayDir, `${key}-${name}.json`), "utf8"));
    const replay = replayDir ? {start: await readFixture("start"), snapshot: await readFixture("snapshot")} : null;
    if (replay) {
      const task = await fetch(api + "/v1/harness/tasks/" + encodeURIComponent(replay.snapshot.task_id),
        {headers:{"x-user-id":replay.start.owner}, signal:AbortSignal.timeout(15000)});
      if (!task.ok) throw Error(`Could not read frozen task pointer: ${task.status}`);
      replay.task = await task.json();
      await save(`${key}-task`, replay.task);
    }
    const page = await browser.newPage({viewport:{width:1440,height:1000}});
    const posts = [];
    const denied = [];
    await page.route(api + "/v1/harness/**", r => {
      const req = r.request();
      const path = new URL(req.url()).pathname;
      if (req.method() === "POST" && path !== "/v1/harness/runs") {
        denied.push(path);
        return r.abort();
      }
      if (replay) {
        const headers = {"access-control-allow-origin": web};
        if (req.method() === "POST" && path === "/v1/harness/runs") {
          return r.fulfill({headers, status: replay.start.http, json: {...replay.start.start, run: replay.snapshot}});
        }
        if (req.method() === "GET" && path.startsWith("/v1/harness/runs/")
            && decodeURIComponent(path.split("/").at(-1)) === replay.snapshot.run_id) {
          return r.fulfill({headers, json: replay.snapshot});
        }
        if (req.method() === "GET" && path.startsWith("/v1/harness/tasks/")
            && decodeURIComponent(path.split("/").at(-1)) === replay.snapshot.task_id) {
          return r.fulfill({headers, json:replay.task});
        }
        if (path.endsWith("/events")) {
          return r.fulfill({headers, contentType:"text/event-stream", body:": frozen receipt\n\n"});
        }
      }
      return r.continue({headers:{...req.headers(), "x-user-id":owner}});
    });
    page.on("request", r => {
      if (r.url().startsWith(api) && r.method() === "POST") posts.push(new URL(r.url()).pathname);
    });
    await page.goto(web);
    await page.getByRole("button", {name:"Demo 1 · 单任务协作", exact:true}).click();
    await page.getByRole("button", {name:"新建任务", exact:true}).click();
    await page.locator(".task-composer .office-division-examples > summary").click();
    await page.getByRole("button", {name:entry.title, exact:true}).click();
    await page.locator(".loop-contract-settings > summary").click();
    await page.getByLabel("最大轮次", {exact:true}).fill("2");
    await page.getByLabel("模型调用", {exact:true}).fill("6");
    await page.getByLabel("Agent 执行时间", {exact:true}).fill("240");
    expect(posts).toEqual([]);
    const starting = page.waitForResponse(r => r.url() === api + "/v1/harness/runs" && r.request().method() === "POST");
    await page.getByRole("button", {name:"启动 Control Loop", exact:true}).click();
    const response = await starting;
    const start = await response.json();
    const payload = response.request().postDataJSON();
    await save(`${key}-start`, {owner, http:response.status(), payload, start});
    expect(response.status()).toBe(202);
    expect(payload).toMatchObject({output_preference:"analysis_only", loop:{max_rounds:2, max_model_calls:6, deadline_seconds:240}});
    expect(payload.simulated).toBeFalsy();
    expect(payload).not.toHaveProperty("action");
    const read = async path => {
      const r = await fetch(api + path, {headers:{"x-user-id":owner}, signal:AbortSignal.timeout(15000)});
      if (!r.ok) throw Error(`${path}: ${r.status}`);
      return r.json();
    };
    const url = "/v1/harness/runs/" + encodeURIComponent(start.run.run_id);
    const end = Date.now() + 270000;
    let snap = replay?.snapshot;
    if (!replay) {
      do {
        snap = await read(url);
        if (["completed","waiting_input","paused","failed","stopped"].includes(snap.status)) break;
        await new Promise(r => setTimeout(r, 2600));
      } while (Date.now() < end);
    }
    await save(`${key}-snapshot`, snap);
    expect(["completed","waiting_input","paused","failed","stopped"]).toContain(snap.status);
    const division = page.getByRole("region", {name:"任务看板"});
    await division.waitFor({state:"visible", timeout:18000});
    const description = await division.isVisible() ? await division.innerText() : null;
    if (description) await division.screenshot({path:resolve(out, `${key}-division.png`)});
    await page.screenshot({path:resolve(out, `${key}-screen.png`)});
    const decision = division.getByRole("button", {name:"查看问题与选项", exact:true}).first();
    const proof = division.getByRole("button", {name:"核对原文", exact:true}).first();
    const recovery = division.getByRole("button", {name:"查看恢复方式", exact:true}).first();
    if (replay) {
      await expect(recovery).toBeVisible();
      await expect(division.getByText("目前没有需要你判断的业务问题。")).toBeVisible();
      await expect(decision).toHaveCount(0);
      await page.setViewportSize({width:390,height:920});
      const close = page.getByRole("button", {name:"收起工作区导航"});
      if (await close.isVisible()) await close.click();
      await expect(recovery).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBeTruthy();
      await division.screenshot({path:resolve(out, `${key}-mobile.png`)});
    }
    const detail = await recovery.isVisible() ? recovery : await decision.isVisible() ? decision : await proof.isVisible() ? proof : null;
    let dialog = null;
    if (detail) {
      await detail.click();
      const review = page.getByRole("dialog").last();
      await review.waitFor({state:"visible"});
      dialog = await review.innerText();
      if (replay) {
        await expect(review).toContainText("不需要修改文件");
        await expect(review.getByRole("radiogroup")).toHaveCount(0);
        await expect(review.getByRole("button", {name:"让 Agent 重新查找依据",exact:true})).toBeEnabled();
      }
      await review.screenshot({path:resolve(out, `${key}-evidence.png`)});
    }
    const catalog = (await read("/v1/harness/workspace")).folders.flatMap(f => f.files);
    const references = {};
    for (const f of snap.result?.findings ?? []) for (const a of f.evidence_anchors ?? []) {
      if (references[a.file_ref]) continue;
      references[a.file_ref] = catalog.find(file => file.file_ref === a.file_ref)?.display_label ?? null;
    }
    await save(`${key}-ui`, {description, dialog, posts, denied, references});
    expect(posts).toEqual(["/v1/harness/runs"]);
    expect(denied).toEqual([]);
    console.log(JSON.stringify({key, status:snap.status, calls:snap.budget.model_calls_used,
      modeledFindings:snap.result?.findings?.length ?? 0, decisions:snap.decision_requests?.length ?? 0, detail:Boolean(dialog)}));
    await page.close();
  }));
  const errors = results.filter(result => result.status === "rejected").map(result => result.reason);
  if (errors.length) throw new AggregateError(errors, "Demo 1 paired browser observation failed");
} finally {
  await browser.close();
}
