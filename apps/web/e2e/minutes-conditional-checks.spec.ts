import { expect, test } from "@playwright/test";

for (const mixed of [false, true]) {
  test(`conditional agenda records never start a run: mixed=${mixed}`, async ({page}, info) => {
    await page.addInitScript(() => localStorage.setItem("office-agent-demo-simulated", "1"));
    const starts: string[] = [];
    page.on("request", req => {
      if (req.method() === "POST" && req.url().endsWith("/runs")) starts.push(req.postData() ?? "");
    });
    await page.goto("/");
    await page.getByRole("button", {name:"Demo 2 · 自适应执行",exact:true}).click();
    await page.getByRole("button", {name:"新建任务",exact:true}).click();
    const batch = page.getByRole("region", {name:"多任务待办",exact:true});
    await batch.getByText("从会议纪要拆分待办").click();
    const later = "1、毕业时需要确认性能记录是否达到交付要求。";
    const current = "2、核对《外卖商户BD岗位JD.docx》里的学历要求。";
    const minutes = ["议题1、技术评审", "会议结论：", "1、暂不同意新建。", "遗留问题：", later, ...(mixed ? [current] : [])].join("\n");
    await batch.getByLabel("会议纪要",{exact:true}).fill(minutes);
    await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
    const notes = batch.getByRole("region",{name:"届时核对"});
    await notes.getByText("毕业时 · 议题1、技术评审").click();
    await expect(notes.getByText(later, {exact:true})).toBeVisible();
    await expect(notes.getByRole("checkbox")).toHaveCount(0);
    await expect(batch.getByRole("checkbox")).toHaveCount(mixed ? 1 : 0);
    expect(starts).toHaveLength(0);
    await batch.screenshot({path:info.outputPath("current-and-later.png")});
    const start = batch.getByRole("button",{name:/^开始.*待办/});
    if (!mixed) {
      await expect(start).toHaveCount(0);
      return;
    }
    const receipt = page.waitForResponse(r => r.request().method()==="POST" && r.url().endsWith("/runs"));
    await start.click();
    expect((await receipt).ok()).toBe(true);
    expect(starts).toHaveLength(1);
    expect(JSON.parse(starts[0]).instruction).toContain("学历要求");
    expect(starts[0]).not.toMatch(/毕业时|暂不同意新建|deferred_checks/);
  });
}
