import { expect, test, type Page } from "@playwright/test";

const assigned = "小陆：这件事我接手。";
const office = "请从《外卖商户BD岗位JD.docx》摘录学历要求并保留原句。";
async function editor(page: Page, minutes: string, mobile = false) {
  await page.setViewportSize({width:mobile ? 390 : 1440, height:900});
  await page.addInitScript(() => localStorage.setItem("office-agent-demo-simulated","1"));
  await page.goto("/");
  if (mobile) await page.getByRole("button",{name:"展开工作区导航"}).click();
  await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
  if (mobile) await page.getByRole("button",{name:"展开工作区导航"}).click();
  await page.getByRole("button",{name:"新建任务",exact:true}).click();
  const close = page.getByRole("button",{name:"收起工作区导航"});
  if (mobile && await close.isVisible()) await close.click();
  const batch = page.getByRole("region",{name:"多任务待办",exact:true});
  await batch.getByText("从会议纪要拆分待办").click();
  await batch.getByLabel("会议纪要",{exact:true}).fill(minutes);
  await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
  return batch;
}

test("empty list can preserve a particular repeated handoff without running it", async ({page}, info) => {
  const minutes = ["主持：先讨论甲项目。", assigned, "主持：下面是乙项目。", assigned].join("\n");
  const posts: string[] = [];
  page.on("request",r => {if (r.method()==="POST") posts.push(r.url());});
  const firstSplit = page.waitForResponse(r=>r.url().endsWith("/minutes/split"));
  const batch = await editor(page,minutes,true);
  const response = await firstSplit;
  expect(response.ok()).toBe(true);
  expect(await response.json()).toMatchObject({method:"rules",todos:[]});
  const recover = batch.getByRole("button",{name:"到确认页补记人工跟进"});
  await expect(recover).toBeVisible();
  await batch.getByLabel("会议纪要",{exact:true}).fill(minutes+"\n散会。");
  await expect(recover).toHaveCount(0);
  await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
  await recover.click();
  await batch.getByText("从原文补记人工跟进",{exact:true}).click();
  const line = batch.getByLabel("纪要原文行");
  await line.selectOption("4");
  await batch.getByRole("button",{name:"记为人工跟进",exact:true}).click();
  const note = batch.getByRole("region",{name:"人工跟进线索"});
  await note.getByText("人工补记 · 第 4 行").click();
  await note.getByText("本处上下文").click();
  await expect(note.getByText("前文：主持：下面是乙项目。")).toBeVisible();
  await expect(note.getByText(assigned,{exact:true})).toBeVisible();
  await line.selectOption("4");
  await expect(batch.getByRole("button",{name:"记为人工跟进",exact:true})).toBeDisabled();
  await expect(batch.getByRole("button",{name:/^开始.*待办/})).toHaveCount(0);
  expect(await batch.evaluate(el => el.scrollWidth <= el.clientWidth+1)).toBe(true);
  await batch.screenshot({path:info.outputPath("handoff-mobile.png")});
  await note.getByRole("button",{name:"撤回第 4 行人工补记"}).click();
  await expect(note).toHaveCount(0);
  expect(posts.filter(url=>url.endsWith("/runs"))).toHaveLength(0);
  expect(posts.filter(url=>url.endsWith("/minutes/split"))).toHaveLength(2);
});

test("a rejected split cannot masquerade as an empty confirmed list", async ({page}) => {
  await page.route("**/minutes/split",r=>r.fulfill({status:422,json:{detail:"未能核清各份交付物。"}}));
  const batch = await editor(page,assigned + "\n" + office);
  await expect(batch.getByText("未能核清各份交付物。")).toBeVisible();
  await expect(batch.getByRole("button",{name:"到确认页补记人工跟进"})).toHaveCount(0);
});

test("explicit handoff excludes a grouped work order but not an unrelated real start", async ({page}) => {
  const group = "请将两项进度整理成周报。";
  const done = "小李：核对工作已经结束。";
  const starts: string[] = [];
  page.on("request",r=>{if (r.method()==="POST" && r.url().endsWith("/runs")) starts.push(r.postData()!);});
  await page.route("**/minutes/split",r=>r.fulfill({json:{method:"model",is_multi:true,summary:"",todos:[
    {title:"交周报",instruction:group,source_quote:group,member_quotes:[assigned,done]},
    {title:"摘录要求",instruction:office,source_quote:office},
    {title:"来源不明",instruction:"另列一份周报。",source_quote:"未在原文出现"},
  ]}}));
  const batch = await editor(page,[group,assigned,done,office].join("\n"));
  await batch.getByText("从原文补记人工跟进",{exact:true}).click();
  const line = batch.getByLabel("纪要原文行"), add = batch.getByRole("button",{name:"记为人工跟进",exact:true});
  await line.selectOption("2");
  await expect(add).toBeDisabled();
  const grouped = batch.getByRole("checkbox",{name:"纳入待办 1"});
  await grouped.uncheck();
  await add.click();
  await expect(grouped).toBeDisabled();
  await batch.getByText("未定位到原句 · 查看纪要").click();
  await batch.getByRole("radio",{name:"第 2 行："+assigned}).check();
  await expect(batch.getByRole("button",{name:"采用所选原文并纳入"})).toBeDisabled();
  await batch.getByText("人工补记 · 第 2 行").click();
  await batch.getByRole("button",{name:"撤回第 2 行人工补记"}).click();
  await expect(grouped).toBeEnabled();
  await expect(grouped).not.toBeChecked();
  await line.selectOption("2");
  await add.click();
  expect(starts).toHaveLength(0);
  const receipt = page.waitForResponse(r=>r.request().method()==="POST" && r.url().endsWith("/runs"));
  await batch.getByRole("button",{name:/^开始.*待办/}).click();
  expect((await receipt).ok()).toBe(true);
  expect(starts.map(body=>JSON.parse(body).instruction)).toEqual([office]);
  expect(starts[0]).not.toContain("小陆");
  await expect(batch.getByText("人工补记 · 第 2 行")).toBeVisible();
});
