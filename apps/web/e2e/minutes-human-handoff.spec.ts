import { expect, test } from "@playwright/test";

const exception = "核对吴嘉木的权限例外：请对照《3月20日-4月20日入职时间表.csv》的个人备注，判断能否按尚未批准的申请给他开通 GitHub Enterprise。不开通研发权限的备注若与申请冲突，需要负责人决定，不要自行裁决。";
const hiring = "摘录岗位要求：请阅读《外卖商户BD岗位JD.docx》，摘出明确的学历要求并附原文。";

for (const width of [1440, 390]) {
  test(`a meeting item needs a decision while its peer finishes at ${width}px`, async ({page}, info) => {
    await page.setViewportSize({width, height: 950});
    await page.addInitScript(() => localStorage.setItem("office-agent-demo-simulated", "1"));
    const writes: string[] = [];
    const runs: {id: string; url: string; headers: Record<string,string>}[] = [];
    page.on("request", request => {
      if (request.method() === "POST") writes.push(new URL(request.url()).pathname);
    });
    page.on("response", async response => {
      const req = response.request();
      if (req.method() !== "POST" || !req.url().endsWith("/v1/harness/runs") || !response.ok()) return;
      const {run} = await response.json();
      const owner = req.headers()["x-user-id"];
      runs.push({id:run.run_id, url:req.url(), headers:owner ? {"x-user-id":owner} : {}});
    });
    await page.goto("/");
    if (width === 390) await page.getByRole("button",{name:"展开工作区导航"}).click();
    await page.getByRole("button",{name:"Demo 2 · 自适应执行",exact:true}).click();
    if (width === 390) await page.getByRole("button",{name:"展开工作区导航"}).click();
    await page.getByRole("button",{name:"新建任务",exact:true}).click();
    const close = page.getByRole("button",{name:"收起工作区导航"});
    if (width === 390 && await close.isVisible()) await close.click();
    const batch = page.getByRole("region",{name:"多任务待办",exact:true});
    const decisionIndex = batch.getByRole("navigation", {name:"本批待判断的问题"});
    await expect(decisionIndex).toHaveCount(0);
    await batch.getByText("从会议纪要拆分待办").click();
    await batch.getByLabel("会议纪要",{exact:true}).fill(`本周待办：\n1. ${exception}\n2. ${hiring}`);
    await batch.getByRole("button",{name:"拆分待办",exact:true}).click();
    await expect(batch.getByRole("checkbox",{checked:true})).toHaveCount(2);
    expect(writes.filter(path => path.endsWith("/runs"))).toHaveLength(0);
    await batch.getByRole("button",{name:"开始全部待办"}).click();
    const rows = batch.locator(":scope > ol > li");
    await expect(rows.nth(0).getByText("仍有未完成项",{exact:true})).toBeVisible({timeout:35000});
    await expect(rows.nth(1).getByText(/^分析已完成/)).toBeVisible();
    await expect(batch.getByText("1 / 2 项已完成",{exact:true})).toBeVisible();
    expect(runs).toHaveLength(2);
    const snapshots = await Promise.all(runs.map(async r => {
      const res = await page.request.get(`${r.url}/${r.id}`, {headers:r.headers});
      expect(res.ok()).toBe(true);
      return await res.json();
    }));
    expect(new Set(snapshots.map(s => s.task_id)).size).toBe(2);
    for (const s of snapshots) {
      expect(s.status).toBe("completed");
      expect(s.simulated).toBe(true);
      expect(s.model_receipt.called).toBe(false);
    }
    const waiting = snapshots.find(s => s.workflow.nodes.some((n:{ref_kind:string}) => n.ref_kind === "judgment"));
    expect(waiting).toBeTruthy();
    const gate = waiting.workflow.nodes.find((n:{kind:string;ref_kind:string}) => n.kind === "human_gate" && n.ref_kind === "judgment");
    expect(gate).toBeTruthy();
    const peer = snapshots.find(s => s.run_id !== waiting.run_id);
    expect(peer.workflow.nodes.some((n:{kind:string}) => n.kind === "human_gate")).toBe(false);
    expect(waiting.workflow.nodes.find((n:{node_id:string}) => n.node_id === "deliver").status).toBe("pending");
    await expect(rows.nth(0).getByText("任务状态 · 待你判断")).toBeVisible();
    await expect(rows.nth(0).getByText("维持现规则，还是整理变更申请？").last()).toBeVisible();
    const before = writes.length;
    await batch.screenshot({path:info.outputPath("batch-handoff.png")});
    const tree = rows.nth(0).getByRole("region",{name:"这项待办的流程"});
    await tree.locator(`[data-node="${gate.node_id}"]`).click();
    await tree.getByRole("button",{name:"查看详情"}).click();
    await expect(tree.locator(".wf-detail")).toBeVisible();
    await tree.locator(".wf-detail").screenshot({path:info.outputPath("judgment-detail.png")});
    await tree.getByRole("button",{name:"关闭详情"}).click();
    await rows.nth(0).locator(".todo-tree-toggle").click();
    await expect(tree).toHaveCount(0);
    const jump = decisionIndex.getByRole("button", {name:new RegExp("待办 1.*维持现规则")});
    await expect(decisionIndex.getByRole("button")).toHaveCount(1);
    await batch.screenshot({path:info.outputPath("judgment-index.png")});
    await jump.focus();
    await page.keyboard.press("Enter");
    await expect(tree.locator(".wf-detail")).toBeFocused();
    await expect(tree.locator(".wf-detail")).toHaveAccessibleName(gate.label + " 详情");
    await expect(rows.nth(1).locator(".wf-detail")).toHaveCount(0);
    await tree.getByRole("button",{name:"关闭详情"}).click();
    await expect(jump).toBeFocused();
    await jump.click();
    await expect(tree.locator(".wf-detail")).toBeFocused();
    // Projection-only cases: node IDs need not be unique across separate runs.
    let projection: "twins" | "source" | "scope" = "twins";
    await page.route("**/v1/harness/runs?limit=20", async route => {
      const response = await route.fetch(), data = await response.json();
      if (projection === "twins") {
        const sibling = data.runs.find((r:{run_id:string})=>r.run_id === peer.run_id);
        sibling.workflow.nodes.push({...gate, label:"是否交由项目组复核？"});
      } else {
      for (const run of data.runs) if (run.run_id === waiting.run_id) {
        if (projection === "scope") {
          run.status = "waiting_input";
          run.events.at(-1).event_name = "automatic_scope_blocked";
          run.workflow.nodes = run.workflow.nodes.filter((n:{kind:string})=>n.kind !== "human_gate");
          run.workflow.state.status = "waiting_human";
          run.workflow.state.label = "超出只读范围";
        } else for (const n of run.workflow.nodes) if (n.node_id === gate.node_id) {
          n.ref_kind = "source_choice"; n.status_label = "待核对依据";
        }
      }
      }
      await route.fulfill({response,json:data});
    });
    const second = decisionIndex.getByRole("button", {name:/待办 2.*交由项目组/});
    await expect(decisionIndex.getByRole("button")).toHaveCount(2);
    await second.click();
    await expect(rows.nth(1).locator(".wf-detail")).toBeFocused();
    await expect(rows.nth(1).locator(".wf-detail")).toHaveAccessibleName("是否交由项目组复核？ 详情");
    await expect(tree.locator(".wf-detail")).toHaveCount(0);
    await jump.click();
    projection = "source";
    await expect(decisionIndex).toHaveCount(0);
    await expect(tree.locator(".wf-detail")).toHaveCount(0);
    projection = "scope";
    await expect(tree.getByText("任务状态 · 超出只读范围")).toBeVisible();
    await expect(rows.nth(0).locator(".todo-receipt").getByText("回执：本轮分析未启动",{exact:true})).toBeVisible();
    await expect(rows.nth(1).locator(".todo-receipt").getByText("回执：模拟运行 · 不计真实模型回执",{exact:true})).toBeVisible();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
    await expect(decisionIndex).toHaveCount(0);
    expect(writes).toHaveLength(before);
  });
}
