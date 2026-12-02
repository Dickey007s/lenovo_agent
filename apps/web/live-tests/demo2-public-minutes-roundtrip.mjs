// Observe one explicitly selected readonly task from a public meeting in loopback only.
import { chromium, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import { resolve } from "node:path";

const out = process.argv[2] && resolve(process.argv[2]);
if (process.env.DEMO2_PUBLIC_MINUTES_LIVE !== "1" || !out) throw Error("Opt in and supply a fresh output directory");
const api = "http://localhost:8363";
const owner = "qa-public-minutes-" + Date.now();
const replayDir = process.argv[3] && resolve(process.argv[3]);
const read = async name => JSON.parse(await fs.readFile(resolve(replayDir, name + ".json"), "utf8"));
const replay = replayDir ? {
  freeze: await read("freeze"), split: await read("split"), start: await read("start"), snapshot: await read("snapshot"),
} : null;
const chunks = [];
if (!replay) for await (const chunk of process.stdin) chunks.push(chunk);
const minutes = replay?.freeze.minutes ?? Buffer.concat(chunks).toString("utf8").replaceAll("\r\n", "\n").trim();
const phrases = ["NewIP开启后内存占用", "与js社区已有的事件组件", "标准H5页面", "同步提供详细的开发说明文档"];
if (!phrases.every(p => minutes.includes(p)) || minutes.includes("@")) throw Error("Unexpected public minutes projection");
await fs.mkdir(out);
const save = (name, data) => fs.writeFile(resolve(out, name + ".json"), JSON.stringify(data, null, 2), { flag: "wx" });
const get = async path => {
  const r = await fetch(api + path, {headers: {"x-user-id": owner}, signal: AbortSignal.timeout(15000)});
  if (!r.ok) throw Error(`GET ${path}: ${r.status}`);
  return r.json();
};
const catalog = await get("/v1/harness/workspace");
const labels = catalog.folders.flatMap(f => f.files.map(x => x.display_label));
await save("freeze", {
  source: "https://lists.openatom.io/hyperkitty/list/dev@openharmony.io/message/L2MRCGY4OJNDCKNBQCLQ4XA3ZVHSDZ24/",
  minutes, hash: createHash("sha256").update(minutes).digest("hex"),
  owner, labels, phrases, replay: Boolean(replay), expected: "One selected NewIP read-only request. No approval or measured memory claim without target data.",
});
const browser = await chromium.launch({channel: "msedge"});
try {
  const page = await browser.newPage({viewport: {width: 1440, height: 1040}});
  const posts = [];
  await page.route(api + "/v1/harness/**", r => {
    const request = r.request();
    const path = new URL(request.url()).pathname;
    if (replay) {
      const headers = {"access-control-allow-origin": "http://localhost:3363"};
      if (request.method() === "POST" && path.endsWith("/minutes/split")) {
        return r.fulfill({headers, status: replay.split.http, json: replay.split.split});
      }
      if (request.method() === "POST" && path.endsWith("/runs")) {
        return r.fulfill({headers, status: replay.start.http, json: {...replay.start.start, run: replay.snapshot}});
      }
      if (request.method() === "GET" && path.startsWith("/v1/harness/runs/")
          && decodeURIComponent(path.split("/").at(-1)) === replay.snapshot.run_id) {
        return r.fulfill({headers, json: replay.snapshot});
      }
      if (path.endsWith("/events")) {
        return r.fulfill({headers, contentType: "text/event-stream", body: ": closed frozen receipt\n\n"});
      }
      if (request.method() === "POST") return r.abort();
    }
    return r.continue({headers: {...request.headers(), "x-user-id": owner}});
  });
  page.on("request", r => {
    if (r.method() === "POST" && r.url().startsWith(api)) posts.push(new URL(r.url()).pathname);
  });
  await page.goto("http://localhost:3363");
  await page.getByRole("button", {name: "Demo 2 · 自适应执行", exact: true}).click();
  await page.getByRole("button", {name: "新建任务", exact: true}).click();
  const batch = page.getByRole("region", {name: "多任务待办", exact: true});
  await batch.getByText("从会议纪要拆分待办").click();
  await batch.getByLabel("会议纪要", {exact: true}).fill(minutes);
  const splitting = page.waitForResponse(r => r.url() === api + "/v1/harness/minutes/split", {timeout: 90000});
  await batch.getByRole("button", {name: "拆分待办", exact: true}).click();
  const splitResponse = await splitting;
  const split = await splitResponse.json();
  await save("split", {http: splitResponse.status(), split});
  expect(splitResponse.ok()).toBeTruthy();
  const todos = split.todos;
  const index = todos.findIndex(t => t.source_quote.includes(phrases[0]));
  expect(index).toBeGreaterThanOrEqual(0);
  expect(todos.map(t => phrases.filter(p => t.source_quote.includes(p))).flat().sort()).toEqual([...phrases].sort());
  expect(todos.every(t => minutes.includes(t.source_quote))).toBeTruthy();
  for (const [i] of todos.entries()) {
    const box = batch.getByRole("checkbox", {name: `纳入待办 ${i + 1}`, exact: true});
    await box.setChecked(i === index);
  }
  expect(posts).toEqual(["/v1/harness/minutes/split"]);
  await batch.screenshot({path: resolve(out, "confirmation.png")});
  const starting = page.waitForResponse(r => r.request().method() === "POST" && r.url() === api + "/v1/harness/runs",
    {timeout: 45000});
  await batch.getByRole("button", {name: "开始所选待办（1）", exact: true}).click();
  const startResponse = await starting;
  const start = await startResponse.json();
  const payload = startResponse.request().postDataJSON();
  await save("start", {http: startResponse.status(), payload, start});
  expect(startResponse.status()).toBe(202);
  expect(payload.instruction).toBe(todos[index].instruction);
  expect(payload).toMatchObject({execution_policy: "automatic_readonly", output_preference: "analysis_only"});
  expect(payload).not.toHaveProperty("action");
  expect(payload.simulated).toBeFalsy();
  const id = start.run.run_id;
  let snapshot = replay?.snapshot;
  const waitUntil = Date.now() + 180000;
  if (!replay) {
    do {
      snapshot = await get("/v1/harness/runs/" + encodeURIComponent(id));
      if (["completed", "failed", "stopped", "paused", "waiting_input"].includes(snapshot.status)
        && snapshot.rounds.at(-1)?.next_step?.decision !== "dispatch_workers") break;
      await new Promise(r => setTimeout(r, 2200));
    } while (Date.now() < waitUntil);
  }
  await save("snapshot", snapshot);
  const row = batch.locator(":scope > ol > li").filter({has: page.getByRole("button", {name: "查看任务", exact: true})});
  await expect(row).toHaveCount(1, {timeout: 25000});
  if (snapshot.topology_admission) await expect(row.locator(".todo-receipt")).toContainText("分工：");
  await batch.screenshot({path: resolve(out, "result.png")});
  if (replay) {
    await expect(batch.locator(".todo-total")).toHaveText("0 / 1 项已完成");
    await expect(row.getByText("执行已结束 · 尚未完成交付", {exact: true})).toBeVisible();
    await expect(row.getByText("暂无已核对结果", {exact: true})).toBeVisible();
    await expect(row.getByText("任务状态 · 已完成", {exact: true})).toHaveCount(0);
    await expect(row.getByRole("button", {name: /^汇总核对，未完成交付/})).toBeVisible();
    await expect(row.getByText("汇总核对 · 交付", {exact: true})).toHaveCount(0);
    await page.setViewportSize({width: 390, height: 950});
    const close = page.getByRole("button", {name: "收起工作区导航"});
    if (await close.isVisible()) await close.click();
    await expect(row.getByText("执行已结束 · 尚未完成交付", {exact: true})).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    await batch.screenshot({path: resolve(out, "mobile.png")});
  }
  await save("ui", {posts, row: await row.innerText(), status: snapshot.status,
    delegated: snapshot.workflow?.state?.delegated_count, calls: snapshot.budget.model_calls_used,
    findings: snapshot.result?.findings?.length ?? 0, artifacts: snapshot.workspace_artifacts?.length ?? 0,
    tail: snapshot.events.slice(-6).map(e => e.event_name)});
  expect(posts).toEqual(["/v1/harness/minutes/split", "/v1/harness/runs"]);
  console.log(JSON.stringify({status: snapshot.status, calls: snapshot.budget.model_calls_used,
    tail: snapshot.events.slice(-6).map(e => e.event_name)}));
} finally {
  await browser.close();
}
