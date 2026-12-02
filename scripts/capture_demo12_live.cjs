// Capture the original product routes, using real saved Runs and no API mocks.
const { chromium, expect } = require("../apps/web/node_modules/@playwright/test");
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  const [runId, label = "run", view = "progress", baseUrl = "http://localhost:3000", outputFolder = "docs/reports/demo12-reliability-20260920/screenshots"] = process.argv.slice(2);
  if (!runId) throw new Error("Provide an existing Run ID; this script never starts a task");
  const output = path.resolve(outputFolder);
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  const context = await browser.newContext({ viewport: { width: 1920, height: 1200 }, deviceScaleFactor: 1.5 });
  await context.addInitScript(id => sessionStorage.setItem("office-agent:forte-public-office:active-run", id), runId);
  const page = await context.newPage();
  const errors = [];
  const posts = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => { if (request.method() === "POST") posts.push(request.url()); });
  const checks = [];
  try {
    await page.goto(new URL("/agent-capabilities", baseUrl).href);
    await expect(page.getByTestId("agent-progress-summary")).toBeVisible({ timeout: 45000 });
    if (view === "collaboration") {
      await page.getByTestId("agent-collaboration-tab").click();
      await expect(page.getByTestId("collaboration-overview")).toBeVisible();
    } else if (view === "execution") {
      await page.getByRole("button", { name: "查看完整执行记录", exact: true }).click();
      await expect(page.getByTestId("agent-execution-details")).toBeVisible();
    } else if (view === "outcome") {
      await page.getByRole("button", { name: /^查看(?:已生成)?成果$/ }).first().click();
      await expect(page.locator(".cap-result-detail")).toBeVisible();
      await page.locator(".cap-result-detail").scrollIntoViewIfNeeded();
    } else {
      const coverage = page.locator(".model-input-coverage > summary");
      if (await coverage.count()) await coverage.first().click();
    }
    for (const [width, height] of [[1920, 1200], [390, 844]]) {
      await page.setViewportSize({ width, height });
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: path.join(output, `${label}-${width}-viewport.png`) });
      const contentHeight = await page.getByTestId("agent-capabilities-page").evaluate(node => node.scrollHeight);
      // Expand only the scroll container for a complete capture, not the product UI.
      const captureStyle = await page.addStyleTag({ content: "html, body { height: auto !important; overflow: visible !important; } .agent-capabilities-page { height: auto !important; overflow: visible !important; }" });
      await page.evaluate(() => {
        document.querySelector(".agent-capabilities-page").scrollTop = 0;
        window.scrollTo(0, 0);
      });
      const metrics = await page.evaluate(() => ({
        width: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth,
        textLength: document.body.innerText.length, height: document.documentElement.scrollHeight,
      }));
      if (metrics.scroll > metrics.width || metrics.textLength < 100 || metrics.height < contentHeight) throw new Error(JSON.stringify(metrics));
      await page.screenshot({ path: path.join(output, `${label}-${width}.png`), fullPage: true });
      checks.push({ viewportWidth: width, viewportHeight: height, ...metrics, completeScrollContainer: true, passed: true });
      await captureStyle.evaluate(node => node.remove());
    }
    await page.reload();
    await expect(page.getByTestId("agent-capabilities-page")).toBeVisible();
    await expect(page.locator(".agent-current-task")).not.toContainText("尚未启动");
    if (errors.length) throw new Error(errors.join("\n"));
    if (posts.length) throw new Error("Viewing a saved result unexpectedly sent a POST");
    fs.writeFileSync(path.join(output, `${label}-checks.json`), JSON.stringify({ runId, view, checks, pageErrors: errors,
      source: "real local API, original /agent-capabilities route; no model calls or mocks", capture: "viewport PNG is unmodified; full-page PNG expands only the page scroll container", refresh: true, postCount: posts.length }, null, 2));
    console.log(JSON.stringify({ label, checks, refresh: true }));
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
