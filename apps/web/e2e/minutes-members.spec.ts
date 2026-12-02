import {expect, test} from "@playwright/test";

const members=["摘录交接单日期。","核对货物件数。"];
const agreement="两项合成会务摘要。";
for (const condition of ["edit","unbound","legacy"] as const) {
  test("minutes member provenance: "+condition, async({page})=>{
    const starts:Record<string,unknown>[]=[];
    await page.route("**/v1/harness/runs",async r=>{
      if(r.request().method()!=="POST") return r.continue();
      starts.push(r.request().postDataJSON());
      return r.fulfill({status:409,json:{detail:"fixture: not started"}});
    });
    await page.route("**/minutes/split",r=>r.fulfill({json:{method:"model",summary:"",is_multi:false,todos:[
      {title:"会务摘要",instruction:[agreement,...members].join("\n"),source_quote:agreement,
       ...(condition==="legacy"?{}:{member_quotes:condition==="edit"?members:[members[0],"不在纪要中的内容"]})}]}}));
    await page.goto("/");
    await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
    await page.getByRole("button",{name:"新建任务",exact:true}).click();
    const batch=page.getByRole("region",{name:"多任务待办",exact:true});
    await batch.getByText("从会议纪要拆分待办",{exact:true}).click();
    await batch.getByLabel("会议纪要",{exact:true}).fill([...members,agreement].join("\n"));
    await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
    if(condition==="unbound"){
      await expect(batch.getByText("拆分结果无法读取，请重新拆分")).toBeVisible();
      await expect(batch.getByRole("checkbox",{name:/纳入待办/})).toHaveCount(0);
    } else if(condition==="legacy"){
      await expect(batch.getByText("拆分时的纪要原句",{exact:true})).toBeVisible();
      await expect(batch.getByText(/合交范围 ·/)).toHaveCount(0);
    } else {
      await batch.getByText("合交范围 · 2 项",{exact:true}).click();
      const edited="改为只摘录交接单日期。";
      await batch.getByLabel("待办 1",{exact:true}).fill(edited);
      await expect(batch.getByText("已编辑 · 原纪要合交范围 · 2 项")).toBeVisible();
      await expect(batch.getByRole("list",{name:"拆分时的成员原句"}).getByRole("listitem")).toHaveText(members);
      expect(starts).toHaveLength(0);
      await batch.getByRole("button",{name:"开始全部待办",exact:true}).click();
      await expect.poll(()=>starts.length).toBe(1);
      expect(starts[0].instruction).toBe(edited);
      expect(starts[0]).not.toHaveProperty("member_quotes");
      return;
    }
    expect(starts).toHaveLength(0);
  });
}
