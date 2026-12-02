import { expect, test } from "@playwright/test";

const quotes = ["主持：谁来把评审纪要发给供应商？", "小陆：我会后负责发送。"];
const instruction = "请从《外卖商户BD岗位JD.docx》摘录学历要求并保留原句。";
for (const [mixed, dense] of [[false, false], [true, false], [false, true], [true, true]]) {
  test(`human notes are not executable: mixed=${mixed}, dense=${dense}`, async ({page}, info) => {
    const width = mixed ? 1440 : 390;
    await page.setViewportSize({width,height:900});
    await page.addInitScript(() => localStorage.setItem("office-agent-demo-simulated","1"));
    const starts: string[]=[];
    page.on("request",r=>{if (r.method()==="POST" && r.url().endsWith("/runs")) starts.push(r.postData()!);});
    const notesData = [{quotes}, ...(dense ? Array.from({length:8}, (_, i)=>({quotes:[`第${i+2}组负责绘制各自的草图。`]})) : [])];
    await page.route("**/minutes/split",r=>r.fulfill({json:{method:"model",is_multi:false,summary:"",human_followups:notesData,
      todos:mixed?[{title:"摘录学历要求",instruction,source_quote:instruction,candidate_kind:"task"}]:[]}}));
    await page.goto("/");
    if (width===390) await page.getByRole("button",{name:"展开工作区导航"}).click();
    await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
    if (width===390) await page.getByRole("button",{name:"展开工作区导航"}).click();
    await page.getByRole("button",{name:"新建任务",exact:true}).click();
    const close=page.getByRole("button",{name:"收起工作区导航"});
    if (width===390 && await close.isVisible()) await close.click();
    const batch=page.getByRole("region",{name:"多任务待办",exact:true});
    await batch.getByText("从会议纪要拆分待办").click();
    await batch.getByLabel("会议纪要",{exact:true}).fill([...notesData.flatMap(n=>n.quotes),...(mixed?[instruction]:[])].join("\n"));
    await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
    const notes=batch.getByRole("region",{name:"人工跟进线索"});
    await notes.getByText("跟进线索 1 · 纪要原话").click();
    for (const q of quotes) await expect(notes.getByText(q,{exact:true})).toBeVisible();
    if (dense) {
      const last = notes.getByText("跟进线索 9 · 纪要原话", {exact:true});
      await expect(last).toBeHidden();
      await notes.getByText("其余 6 条人工线索", {exact:true}).click();
      await last.click();
      await expect(notes.getByText(notesData[8].quotes[0], {exact:true})).toBeVisible();
    }
    await expect(notes.getByRole("checkbox")).toHaveCount(0);
    await expect(batch.getByRole("checkbox")).toHaveCount(mixed?1:0);
    expect(starts).toHaveLength(0);
    expect(await notes.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
    await batch.screenshot({path:info.outputPath("confirmation.png")});
    const start=batch.getByRole("button",{name:/^开始.*待办/});
    if (!mixed) { await expect(start).toHaveCount(0); return; }
    const created=page.waitForResponse(r=>r.request().method()==="POST" && r.url().endsWith("/runs"));
    await start.click();
    expect((await created).ok()).toBe(true); expect(starts).toHaveLength(1);
    expect(JSON.parse(starts[0])).toMatchObject({instruction,output_preference:"analysis_only",execution_policy:"automatic_readonly"});
    for (const q of ["小陆","供应商","human_followups"]) expect(starts[0]).not.toContain(q);
  });
}
