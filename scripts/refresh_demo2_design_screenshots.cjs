/**
 * Refresh Demo 2 screenshots in docs/设计方案/screenshots/ and prototype/boards/
 * after the parallel UI styling conversation finalizes the new Demo 2 look.
 *
 * Safe by default: captures into outputs/demo2-screenshots-refresh/ unless --apply is passed.
 * When --apply is passed, archives frozen 2026-11-15 originals before replacing Demo 2 PNGs.
 *
 * Usage:
 *   node scripts/refresh_demo2_design_screenshots.cjs --help
 *   node scripts/refresh_demo2_design_screenshots.cjs --url http://127.0.0.1:3000
 *   node scripts/refresh_demo2_design_screenshots.cjs --url http://127.0.0.1:3000 --apply --with-boards
 */
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

const ROOT = path.resolve(__dirname, "..");
const SCREENSHOTS_DIR = path.join(ROOT, "docs/设计方案/screenshots");
const BOARDS_DIR = path.join(ROOT, "docs/设计方案/prototype/boards");
const ARCHIVE_DIR = path.join(SCREENSHOTS_DIR, "archive-20261115");
const STAGING_DIR = path.join(ROOT, "outputs/demo2-screenshots-refresh");

function printHelp() {
  console.log(`Demo 2 Screenshot & Prototype Board Refresh Tool
Options:
  --url <base>     Running web app URL (default: http://127.0.0.1:3000)
  --apply          Backup 2026-11-15 Demo 2 PNGs to archive-20261115/ and overwrite docs/设计方案/screenshots & boards
  --with-boards    Re-run python docs/设计方案/prototype/make_boards.py after --apply
  --help           Show this message`);
}

function backupOriginals(files) {
  fs.mkdirSync(ARCHIVE_DIR, { recursive: true });
  for (const file of files) {
    if (!fs.existsSync(file)) continue;
    const dest = path.join(ARCHIVE_DIR, path.basename(file));
    if (!fs.existsSync(dest)) fs.copyFileSync(file, dest);
  }
}

async function main() {
  const args = process.argv.slice(2);
  if (args.includes("--help")) {
    printHelp();
    return;
  }
  const urlIdx = args.indexOf("--url");
  const baseUrl = urlIdx >= 0 && args[urlIdx + 1] ? args[urlIdx + 1] : "http://127.0.0.1:3000";
  const apply = args.includes("--apply");
  const withBoards = args.includes("--with-boards");

  const { chromium } = require(path.join(ROOT, "apps/web/node_modules/@playwright/test"));
  fs.mkdirSync(STAGING_DIR, { recursive: true });

  const browser = await chromium.launch({ channel: "msedge" }).catch(() => chromium.launch());
  const captured = [];
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2 });
    const page = await context.newPage();
    await page.goto(baseUrl, { waitUntil: "networkidle", timeout: 30000 });

    // Switch to Demo 2 workspace
    const d2Btn = page.getByRole("button", { name: /Demo 2/i }).first();
    await d2Btn.click();
    await page.waitForTimeout(400);

    // 1. Capture OfficeVal / C-MAV v2.1 tab (真实文档实战)
    const officevalTab = page.getByRole("tab", { name: /真实文档实战/ });
    if (await officevalTab.count()) {
      await officevalTab.click();
      await page.waitForTimeout(400);
      const outA = path.join(STAGING_DIR, "d2a-90-final.png");
      await page.screenshot({ path: outA });
      captured.push({ stage: outA, targets: [path.join(SCREENSHOTS_DIR, "d2a-90-final.png"), path.join(BOARDS_DIR, "b5_done.png")] });
    }

    // 2. Capture 会议待办 tab + filled example + minutes intake
    const todosTab = page.getByRole("tab", { name: /会议待办/ });
    if (await todosTab.count()) {
      await todosTab.click();
      await page.waitForTimeout(300);
      const outM1 = path.join(STAGING_DIR, "d2m-01-minutes.png");
      await page.screenshot({ path: outM1 });
      captured.push({ stage: outM1, targets: [path.join(SCREENSHOTS_DIR, "d2m-01-minutes.png"), path.join(BOARDS_DIR, "b4_minutes.png")] });

      const fillBtn = page.getByRole("button", { name: /填入示例/ });
      if (await fillBtn.count()) {
        await fillBtn.click();
        await page.waitForTimeout(300);
        const outT0 = path.join(STAGING_DIR, "d2m-02-todos.png");
        await page.screenshot({ path: outT0 });
        captured.push({ stage: outT0, targets: [path.join(SCREENSHOTS_DIR, "d2m-02-todos.png"), path.join(BOARDS_DIR, "b4_todos.png")] });
      }
    }
  } finally {
    await browser.close();
  }

  console.log(`Captured ${captured.length} Demo 2 screenshots into ${STAGING_DIR}`);
  if (!apply) {
    console.log("Dry-run only (docs/设计方案/screenshots untouched). Re-run with --apply when ready to overwrite.");
    return;
  }

  const allTargets = captured.flatMap(item => item.targets);
  backupOriginals(allTargets);
  for (const item of captured) {
    for (const target of item.targets) {
      fs.copyFileSync(item.stage, target);
    }
  }
  console.log(`Backed up originals to ${ARCHIVE_DIR} and updated ${allTargets.length} Demo 2 PNGs.`);

  if (withBoards) {
    execFileSync("python", [path.join(ROOT, "docs/设计方案/prototype/make_boards.py")], { stdio: "inherit" });
  }
}

main().catch(err => {
  console.error(err.message || err);
  process.exitCode = 1;
});
