import { chromium } from "../apps/web/node_modules/@playwright/test/index.mjs";
import fs from "node:fs";
import path from "node:path";

const svgPath = path.resolve("docs/figures/cmav-v21-detailed-architecture-zh.svg");
const pngPath = path.resolve("docs/figures/cmav-v21-detailed-architecture-zh.png");
const svgText = fs.readFileSync(svgPath, "utf8");

const msPw = path.join(process.env.LOCALAPPDATA || "", "ms-playwright");
const shellDirs = fs
  .readdirSync(msPw)
  .filter((name) => /^chromium_headless_shell-\d+$/.test(name))
  .sort()
  .reverse();
const chromiumDirs = fs
  .readdirSync(msPw)
  .filter((name) => /^chromium-\d+$/.test(name))
  .sort()
  .reverse();

const candidates = [
  ...shellDirs.map((dir) => path.join(msPw, dir, "chrome-headless-shell-win64", "chrome-headless-shell.exe")),
  ...chromiumDirs.map((dir) => path.join(msPw, dir, "chrome-win64", "chrome.exe")),
];
const executablePath = candidates.find((p) => fs.existsSync(p));

const browser = await chromium.launch({
  headless: true,
  executablePath,
  args: ["--no-sandbox", "--disable-gpu", "--disable-gpu-compositing", "--disable-software-rasterizer"],
});
try {
  const page = await browser.newPage({
    viewport: { width: 1800, height: 1240 },
    deviceScaleFactor: 2,
  });
  await page.setContent(`<!doctype html><html><body style="margin:0;padding:0;background:#fff">${svgText}</body></html>`, {
    waitUntil: "load",
  });
  await page.locator("svg").screenshot({ path: pngPath });
  console.log(`RENDERED=${pngPath}`);
} finally {
  await browser.close();
}
