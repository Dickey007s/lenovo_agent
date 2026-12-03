const fs = require("node:fs");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { chromium } = require("../../apps/web/node_modules/@playwright/test");

const ROOT = path.resolve(__dirname, "../..");
const SRC_DIR = path.join(ROOT, "docs/设计方案/figures/src");
const OUT_DIR = path.join(ROOT, "docs/设计方案/figures/v3");
const PPT_ASSETS = path.join(ROOT, "docs/presentations/demo2-cmav-report-20261201/assets");
const WEB_URL = process.env.DEMO_WEB_URL || "http://localhost:3000";

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });

  // Copy verified Full-100 charts
  for (const name of ["chart_full100_leaderboard.png", "chart_gate_split_and_f04.png"]) {
    const src = path.join(PPT_ASSETS, name);
    if (fs.existsSync(src)) {
      fs.copyFileSync(src, path.join(OUT_DIR, name));
      console.log("Copied chart:", name);
    }
  }

  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    // 1. Render v3 HTML diagrams at 2x DPI
    const diagrams = [
      { file: "f02_arch_v3.html", out: "f02_arch_v3.png", height: 780 },
      { file: "f05_demo2_flow_v3.html", out: "f05_demo2_flow_v3.png", height: 880 },
      { file: "f06_demo2_tech_v3.html", out: "f06_demo2_tech_v3.png", height: 760 },
    ];
    for (const d of diagrams) {
      const htmlPath = path.join(SRC_DIR, d.file);
      if (!fs.existsSync(htmlPath)) continue;
      const ctx = await browser.newContext({
        viewport: { width: 1600, height: d.height },
        deviceScaleFactor: 2,
      });
      const page = await ctx.newPage();
      await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "networkidle" });
      await page.waitForTimeout(300);
      await page.screenshot({ path: path.join(OUT_DIR, d.out) });
      await ctx.close();
      console.log("Rendered diagram:", d.out);
    }

    // 2. Capture live Demo 2 v3 UI screenshots (redesigned unified diagram-first UI + meeting minutes split)
    const ctx = await browser.newContext({
      viewport: { width: 1440, height: 960 },
      deviceScaleFactor: 2,
      locale: "zh-CN",
    });
    const page = await ctx.newPage();
    page.setDefaultTimeout(25000);
    await page.goto(WEB_URL, { waitUntil: "domcontentloaded" });
    await page.locator(".unified-workbench").waitFor({ state: "visible" });
    await page.waitForTimeout(800);

    // Click 新建任务 if needed, then Demo 2 workspace
    const newTaskBtn = page.getByRole("button", { name: "新建任务", exact: true });
    if (await newTaskBtn.count()) {
      await newTaskBtn.click();
      await page.waitForTimeout(400);
    }
    await page.getByRole("button", { name: /Demo 2/i }).first().click();
    await page.waitForTimeout(800);

    // Capture 真实文档实战 (OfficeVal + C-MAV v2.1)
    const officevalTab = page.getByRole("tab", { name: /真实文档实战/ });
    if (await officevalTab.count()) {
      await officevalTab.click();
      await page.waitForTimeout(1000);
    }

    // Select escalate_multi_agent persisted run pill ("多 Agent") and frame C-MAV topology
    const escalatePill = page.locator(".ov-run-tab").filter({ hasText: /多 Agent/ }).first();
    await escalatePill.click();
    await page.waitForTimeout(800);
    await page.locator(".cmav-shell").first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(OUT_DIR, "d2_v3_cmav_escalate.png") });
    console.log("Captured d2_v3_cmav_escalate.png");

    // Also refresh PPT asset topology & delivery screenshots if folder exists
    if (fs.existsSync(PPT_ASSETS)) {
      fs.copyFileSync(
        path.join(OUT_DIR, "d2_v3_cmav_escalate.png"),
        path.join(PPT_ASSETS, "demo2_fixed_topology.png")
      );
      await page.evaluate(() => {
        const el = document.querySelector(".unified-main-scroll");
        if (el) el.scrollTo({ top: el.scrollHeight, behavior: "instant" });
      });
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(PPT_ASSETS, "demo2_fixed_delivery.png") });
      console.log("Refreshed PPT assets: demo2_fixed_topology.png & demo2_fixed_delivery.png");
    }

    // Select single_fast_path persisted run pill ("单 Agent 放行") and frame C-MAV topology
    const fastPill = page.locator(".ov-run-tab").filter({ hasText: /单 Agent 放行/ }).first();
    await fastPill.click();
    await page.waitForTimeout(800);
    await page.locator(".cmav-shell").first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(OUT_DIR, "d2_v3_cmav_fastpath.png") });
    console.log("Captured d2_v3_cmav_fastpath.png");

    // Switch to 会议待办 tab -> load & split meeting minutes example -> capture d2_v3_minutes_gate.png
    await page.evaluate(() => {
      const el = document.querySelector(".unified-main-scroll");
      if (el) el.scrollTo({ top: 0, behavior: "instant" });
    });
    const todosTab = page.getByRole("tab", { name: /会议待办/ });
    if (await todosTab.count()) {
      await todosTab.click();
      await page.waitForTimeout(500);
    }
    const minutesSummary = page.locator("details.minutes-intake > summary").first();
    if (await minutesSummary.count()) {
      await minutesSummary.click();
      await page.waitForTimeout(300);
      await page.getByRole("button", { name: "载入示例纪要", exact: true }).click();
      await page.waitForTimeout(400);
      const splitResp = page.waitForResponse(
        (r) => r.request().method() === "POST" && r.url().includes("/minutes/split"),
        { timeout: 60000 }
      );
      await page.getByRole("button", { name: /拆分待办/ }).first().click();
      await splitResp;
      await page.waitForTimeout(900);
    }
    await page.screenshot({ path: path.join(OUT_DIR, "d2_v3_minutes_gate.png") });
    console.log("Captured d2_v3_minutes_gate.png");

    await ctx.close();
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
