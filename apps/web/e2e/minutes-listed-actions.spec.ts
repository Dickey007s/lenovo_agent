import { expect, test } from "@playwright/test";

const draft = "核对《外卖商户BD岗位JD.docx》的学历要求，只摘录，不发送。";
const manual = "王同事负责通知供应商。";
const text = ["## 会议摘要", "讨论了几项准备工作。", "## 会议待办", `- ${draft}`, `- ${manual}`,
  "- 待审批通过后再核对合同。", "## 时间轴", "复盘上一周", "## 逐字稿", "整理讨论背景。"].join("\n");

for (const width of [1440, 390]) {
  test(`listed minutes keep their source and require a fresh selection at ${width}px`, async ({ page }, info) => {
    await page.setViewportSize({ width, height: 940 });
    await page.addInitScript(() => localStorage.setItem("office-agent-demo-simulated", "1"));
    const starts: string[] = [];
    page.on("request", request => {
      if (request.method() === "POST" && new URL(request.url()).pathname.endsWith("/runs")) starts.push(request.postData() ?? "");
    });
    await page.goto("/");
    const nav = page.getByRole("button", { name: "展开工作区导航" });
    if (width === 390) await nav.click();
    await page.getByRole("button", { name: "Demo 2 · 自适应执行", exact: true }).click();
    if (width === 390) await nav.click();
    await page.getByRole("button", { name: "新建任务", exact: true }).click();
    const close = page.getByRole("button", { name: "收起工作区导航" });
    if (width === 390 && await close.isVisible()) await close.click();
    const batch = page.getByRole("region", { name: "多任务待办", exact: true });
    await batch.getByText("从会议纪要拆分待办").click();
    await batch.getByRole("textbox", { name: "会议纪要", exact: true }).fill(text);
    await batch.getByRole("button", { name: "拆分待办", exact: true }).click();
    const choose = batch.getByRole("checkbox", { name: "纳入待办 1" });
    const start = batch.getByRole("button", { name: /^开始.*待办/ });
    await expect(choose).not.toBeChecked();
    await expect(start).toBeDisabled();
    await expect(batch.getByRole("checkbox")).toHaveCount(1);
    await batch.getByText("待办原句 · 第 4 行", { exact: true }).click();
    await expect(batch.getByText(`- ${draft}`, { exact: true })).toBeVisible();
    await expect(batch.getByText("本次仅按纪要中的待办列项，未与逐字稿对照。")).toBeVisible();
    const review = batch.getByRole("region", { name: "未纳入执行的纪要条目" });
    await review.getByText("留给人工核对").click();
    await expect(review.getByText(`- ${manual}`, { exact: true })).toBeVisible();
    expect(starts).toHaveLength(0);

    await choose.check();
    await batch.getByRole("textbox", { name: "待办 1", exact: true }).fill(`${draft}附原文。`);
    await expect(start).toBeDisabled();
    await expect(batch.getByText(/第 4 行 · 指令已编辑/)).toBeVisible();
    await choose.check();
    await expect(start).toHaveText("开始所选待办（1）");
    await batch.screenshot({ path: info.outputPath("listed-minute-confirmation.png") });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const started = page.waitForResponse(response => response.request().method() === "POST" && response.url().endsWith("/runs"));
    await start.click();
    expect((await started).ok()).toBe(true);
    expect(starts).toHaveLength(1);
    const payload = JSON.parse(starts[0]);
    expect(payload).toMatchObject({ instruction: `${draft}附原文。`, execution_policy: "automatic_readonly", output_preference: "analysis_only" });
    expect(starts[0]).not.toMatch(/通知供应商|待审批|逐字稿|listed_review|source_quote/);
  });
}
