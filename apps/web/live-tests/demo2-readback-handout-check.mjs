// Offline equipment check: no participant, no server, no answer generation.
import { chromium, expect } from "@playwright/test";
import { createHash } from "node:crypto";
import fs from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

if (!process.argv[2] || !process.argv[3]) throw new Error("Pass the handout directory and a new evidence directory");
const source = resolve(process.argv[2]);
const out = resolve(process.argv[3]);
await fs.mkdir(out);
const hash = data => createHash("sha256").update(data).digest("hex");
const first = hash(await fs.readFile(resolve(source,"卡片-甲.png")));
const second = hash(await fs.readFile(resolve(source,"卡片-乙.png")));
expect(first).not.toEqual(second);
const report = [];
const browser = await chromium.launch({channel:"msedge"});
try {
  for (const form of ["A", "B"]) for (const width of [1024, 1440]) {
    const context = await browser.newContext({offline:true,viewport:{width,height:950}});
    try {
      const page = await context.newPage();
      const external = [];
      page.on("request", r => { if (/^https?:/.test(r.url())) external.push(r.url()); });
      await page.goto(pathToFileURL(resolve(source,`受试页-${form}.html`)).href);
      await expect(page.getByRole("heading", {name:"第一张",exact:true})).toBeVisible();
      await expect(page.getByRole("heading", {name:"第二张",exact:true})).toBeVisible();
      const visible = page.locator("main img");
      await expect(visible).toHaveCount(2);
      const images = await visible.evaluateAll(items => items.map(img => ({
        src:img.src, complete:img.complete, h:img.naturalHeight, w:img.naturalWidth,
        displayWidth:img.clientWidth,
      })));
      const hashes = images.map(img => {
        expect(img.complete && img.h > 0 && img.w > 0).toBe(true);
        expect(img.displayWidth).toBeGreaterThan(720);
        expect(img.src.startsWith("data:image/png;base64,")).toBe(true);
        return hash(Buffer.from(img.src.split(",")[1],"base64"));
      });
      expect(hashes).toEqual(form === "A" ? [first,second] : [second,first]);
      await expect(page.locator("body")).not.toContainText("主持人说明");
      expect(await page.locator("main a[href]").count()).toBe(0);
      expect(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      expect(external).toEqual([]);
      await page.screenshot({path:resolve(out,`form-${form}-${width}.png`),fullPage:true});
      report.push({form,width,imageHashes:hashes,externalRequests:external.length,displayedWidths:images.map(i=>i.displayWidth)});
    } finally {
      await context.close();
    }
  }
} finally {
  await browser.close();
}
await fs.writeFile(resolve(out,"equipment.json"),JSON.stringify({kind:"equipment_only",records:report},null,2),{flag:"wx"});
