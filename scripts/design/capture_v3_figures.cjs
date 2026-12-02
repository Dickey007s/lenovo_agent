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
      const ctx = await browser.newContext({
        viewport: { width: 1600, height: d.height },
        deviceScaleFactor: 2,
      });
      const page = await ctx.newPage();
      await page.goto(pathToFileURL(path.join(SRC_DIR, d.file)).href, { waitUntil: "networkidle" });
      await page.waitForTimeout(300);
      await page.screenshot({ path: path.join(OUT_DIR, d.out) });
      await ctx.close();
      console.log("Rendered diagram:", d.out);
    }

    // 2. Capture live Demo 2 v3 UI screenshots
    const ctx = await browser.newContext({
      viewport: { width: 1440, height: 960 },
      deviceScaleFactor: 2,
      locale: "zh-CN",
    });
    const page = await ctx.newPage();
    page.setDefaultTimeout(20000);
    await page.goto(WEB_URL, { waitUntil: "networkidle" });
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

    // Select escalate_multi_agent persisted run pill ("多 Agent") and scroll to C-MAV visualizer
    const escalatePill = page.locator("button").filter({ hasText: /PPT 第4页图文比例重排.*多 Agent/ }).first();
    await escalatePill.click();
    await page.waitForTimeout(800);
    await page.locator(".cmav-visualizer, .cmav-card, [class*='cmav']").first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(OUT_DIR, "d2_v3_cmav_escalate.png") });
    console.log("Captured d2_v3_cmav_escalate.png");

    // Select single_fast_path persisted run pill ("单 Agent 放行") and scroll to C-MAV visualizer
    const fastPill = page.locator("button").filter({ hasText: /PPT 第4页图文比例重排.*单 Agent 放行/ }).first();
    await fastPill.click();
    await page.waitForTimeout(800);
    await page.locator(".cmav-visualizer, .cmav-card, [class*='cmav']").first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(OUT_DIR, "d2_v3_cmav_fastpath.png") });
    console.log("Captured d2_v3_cmav_fastpath.png");

    // Switch to 会议待办 tab and capture split minutes + todos
    const todosTab = page.getByRole("tab", { name: /会议待办/ });
    if (await todosTab.count()) {
      await todosTab.click();
      await page.waitForTimeout(500);
    }
    const fillBtn = page.getByRole("button", { name: /填入示例|载入示例/ }).first();
    if (await fillBtn.count()) {
      await fillBtn.click();
      await page.waitForTimeout(500);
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
