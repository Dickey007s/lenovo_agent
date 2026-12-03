/**
 * High-fidelity live Playwright recorder for Office Agent v3.0 (Demo 1, Demo 2 C-MAV v2.1, Demo 3 L1-L5 + Mobile).
 * Connects to live http://localhost:3000 + http://127.0.0.1:8010 (model locked: deepseek-v4.1-flash).
 *
 * Usage:
 *   node scripts/design/record_three_demos_v3.cjs [demo1|demo2|demo3|all]
 */
const fs = require("node:fs");
const path = require("node:path");
const { chromium, expect } = require("../../apps/web/node_modules/@playwright/test");

const ROOT = path.resolve(__dirname, "../..");
const OUT = path.join(ROOT, "outputs/demo-videos-v3-20261202");
const WEB = process.env.DEMO_WEB_URL || "http://localhost:3000";
const API = process.env.DEMO_API_URL || "http://127.0.0.1:8010/v1/harness";

const CURSOR_INIT = () => {
  const attach = () => {
    if (document.getElementById("demo-v3-cursor")) return;
    const cursor = document.createElement("div");
    cursor.id = "demo-v3-cursor";
    cursor.style.cssText =
      "position:fixed;left:760px;top:90px;pointer-events:none;z-index:2147483647;width:28px;height:36px;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.35));transition:transform 80ms ease";
    cursor.innerHTML =
      '<svg width="28" height="36" viewBox="0 0 30 38"><path d="M3 2 L3 29 L10 22 L16 35 L22 32 L16 20 L27 20 Z" fill="#12396A" stroke="#ffffff" stroke-width="2.2"/></svg>';
    document.documentElement.append(cursor);
    window.addEventListener("mousemove", (e) => {
      cursor.style.left = e.clientX + "px";
      cursor.style.top = e.clientY + "px";
    });
    window.addEventListener("mousedown", (e) => {
      cursor.style.transform = "scale(0.86)";
      const ring = document.createElement("div");
      ring.style.cssText = `position:fixed;left:${e.clientX - 20}px;top:${e.clientY - 20}px;width:40px;height:40px;border:3px solid #1674e8;border-radius:50%;pointer-events:none;z-index:2147483646;background:rgba(22,116,232,0.16)`;
      document.documentElement.append(ring);
      setTimeout(() => {
        cursor.style.transform = "scale(1)";
        ring.remove();
      }, 520);
    });
  };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", attach, { once: true });
  } else {
    attach();
  }
};

function createHelpers(page, origin) {
  const now = () => (Date.now() - origin) / 1000;
  async function smoothClick(locator) {
    await locator.scrollIntoViewIfNeeded();
    const box = await locator.boundingBox();
    if (!box) {
      await locator.click();
      return;
    }
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 24 });
    await page.waitForTimeout(240);
    await page.mouse.down();
    await page.waitForTimeout(70);
    await page.mouse.up();
    await page.waitForTimeout(520);
  }
  async function point(locator) {
    await locator.scrollIntoViewIfNeeded();
    const box = await locator.boundingBox();
    if (box) {
      await page.mouse.move(box.x + Math.min(box.width / 2, 240), box.y + Math.min(box.height / 2, 60), { steps: 22 });
    }
  }
  async function scrollMain(deltaY) {
    await page.evaluate((dy) => {
      const el = document.querySelector(".unified-main-scroll");
      if (el) el.scrollBy({ top: dy, behavior: "smooth" });
      else window.scrollBy({ top: dy, behavior: "smooth" });
    }, deltaY);
  }
  async function scrollMainTop() {
    await page.evaluate(() => {
      const el = document.querySelector(".unified-main-scroll");
      if (el) el.scrollTo({ top: 0, behavior: "instant" });
      else window.scrollTo({ top: 0, behavior: "instant" });
    });
  }
  return { now, smoothClick, point, scrollMain, scrollMainTop };
}

async function pollRun(runId, maxSec = 170, stopStates = ["completed", "waiting_input", "failed", "stopped"]) {
  const deadline = Date.now() + maxSec * 1000;
  let last = null;
  while (Date.now() < deadline) {
    const res = await fetch(`${API}/runs/${encodeURIComponent(runId)}`);
    if (res.ok) {
      last = await res.json();
      if (stopStates.includes(last.status)) {
        return last;
      }
    }
    await new Promise((r) => setTimeout(r, 1500));
  }
  return last;
}

async function selectDemo1Preset(page, smoothClick, titleText) {
  await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
  await smoothClick(page.getByRole("button", { name: "Demo 1 · 单任务协作", exact: true }));
  const examplesDetails = page.locator("details.office-division-examples").first();
  if (await examplesDetails.count()) {
    const isOpen = await examplesDetails.evaluate((el) => el.hasAttribute("open"));
    if (!isOpen) {
      await smoothClick(examplesDetails.locator("summary").first());
      await page.waitForTimeout(350);
    }
  }
  const presetBtn = page.getByRole("button", { name: new RegExp(titleText) }).first();
  await smoothClick(presetBtn);
  await page.waitForTimeout(700);
}

async function startDemo1Run(page, smoothClick) {
  const startResp = page
    .waitForResponse(
      (r) => r.request().method() === "POST" && r.url().includes("/v1/harness/runs"),
      { timeout: 30000 }
    )
    .catch(() => null);
  const startBtn = page.getByRole("button", { name: /启动 Control Loop|开始执行|提交/ }).first();
  await smoothClick(startBtn);
  const resp = await startResp;
  if (resp && resp.ok()) {
    const data = await resp.json();
    return data.run?.run_id || null;
  }
  return null;
}

async function recordDemo1(browser) {
  console.log("=== Recording Demo 1 (Solo + Human-AI Collaboration on Cases #6 & #7) ===");
  const rawDir = path.join(OUT, "raw-d1");
  fs.mkdirSync(rawDir, { recursive: true });
  const ctx = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    locale: "zh-CN",
    recordVideo: { dir: rawDir, size: { width: 1600, height: 900 } },
  });
  await ctx.addInitScript(CURSOR_INIT);
  const page = await ctx.newPage();
  page.setDefaultTimeout(25000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));

  const origin = Date.now();
  const { now, smoothClick, point, scrollMain, scrollMainTop } = createHelpers(page, origin);
  const scenes = [];
  const srcFile = path.join(OUT, "demo1.webm");

  async function scene(id, title, subtitle, narration, provenance, fn) {
    const start = now();
    if (fn) await fn();
    await page.waitForTimeout(1300);
    const end = now();
    scenes.push({ id, title, subtitle, narration, provenance, source: srcFile, start, end, isMobile: false });
    console.log(`  [Demo1] ${id} ${title}: ${start.toFixed(1)}s -> ${end.toFixed(1)}s`);
  }

  let runId6 = null;
  let runId7 = null;
  try {
    await page.goto(WEB, { waitUntil: "domcontentloaded" });
    await page.locator(".unified-workbench").waitFor({ state: "visible" });
    await page.waitForTimeout(700);

    await scene(
      "d1_01",
      "统一工作台与只读共享资料库",
      "左侧集中托管企业办公资料，原件只读；点击预览资料不会触发模型调用。",
      "欢迎观看场景一单任务与人机协作演示。系统采用统一工作台入口，左侧集中托管企业共享资料，原件始终保持只读。点击预览员工入职时间表，仅用于查阅事实，不会触发模型调用。",
      "实机录屏 · DeepSeek-V4.1-Flash",
      async () => {
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 1 · 单任务协作", exact: true }));
        const csvBtn = page.getByRole("button", { name: /3月20日-4月20日入职时间表/ }).first();
        if (await csvBtn.count()) {
          await smoothClick(csvBtn);
          await page.waitForTimeout(1400);
        }
      }
    );

    await scene(
      "d1_02",
      "协作案例一：新人申请开通 GitHub Enterprise",
      "选用倒数第二个预设任务：现规则清单由 Agent 直接整理，与个人备注冲突的变更申请在停点交给人判断。",
      "接下来用案例库倒数第二个任务演示人机协作：新人吴嘉木申请开通 GitHub Enterprise。选中预设案例后，系统展示预计资料与目标，点击启动 Control Loop，由 DeepSeek-V4.1-Flash 核对个人备注与覆盖规则。",
      "实机录屏 · DeepSeek-V4.1-Flash",
      async () => {
        await selectDemo1Preset(page, smoothClick, "新人申请开通 GitHub Enterprise");
        runId6 = await startDemo1Run(page, smoothClick);
        console.log("  [Demo1] Case #6 runId:", runId6);
        await page.waitForTimeout(1000);
      }
    );

    // Wait outside recorded clip until Case #6 settles
    if (runId6) {
      const settled6 = await pollRun(runId6, 170);
      console.log("  [Demo1] Case #6 settled:", settled6?.status);
      await page.waitForTimeout(1200);
      if (!(await page.locator(".task-responsibility").count())) {
        const item6 = page.locator(".unified-task-items button").filter({ hasText: /新人申请开通 GitHub Enterprise/ }).first();
        if (await item6.count()) {
          await item6.click();
          await page.waitForTimeout(900);
        }
      }
    }

    await scene(
      "d1_03",
      "案例一协作：人机分工与问题审查交互",
      "系统保留现规则清单，将冲突变更单列在“需要你参与”；点开问题审查页核对原文行号并给出人工协作决策。",
      "执行完毕后，中段等待已剪短。页面清晰区分系统已处理与需要你参与两部分：通用软件清单已按规则整理，而与个人不开通备注冲突的权限申请则停下交给人。点开问题审查页，可对照逐字原文行号，在维持现规则与整理变更申请两条路径中做出决策，系统绝不擅自越权开通。",
      "实机录屏 · DeepSeek-V4.1-Flash（中段等待已剪短）",
      async () => {
        await scrollMainTop();
        await page.waitForTimeout(600);
        const respSection = page.locator(".task-responsibility").first();
        if (await respSection.count()) {
          await respSection.scrollIntoViewIfNeeded();
          await page.waitForTimeout(1000);
        }
        const collabBtn = page
          .locator("button")
          .filter({ hasText: /审查并处理|查看问题与选项|查看待决依据/ })
          .first();
        if (await collabBtn.count()) {
          await smoothClick(collabBtn);
          await page.waitForTimeout(1400);
          const dialog = page.locator('[role="dialog"]').first();
          if (await dialog.count()) {
            const feedbackBox = dialog.locator("textarea").first();
            if (await feedbackBox.count()) {
              await smoothClick(feedbackBox);
              await feedbackBox.fill("先维持现规则不开通，请整理一份供负责人审批的变更申请草稿。");
              await page.waitForTimeout(1000);
            }
            const closeBtn = dialog.getByRole("button", { name: /关闭|返回|取消/ }).first();
            if (await closeBtn.count()) {
              await smoothClick(closeBtn);
              await page.waitForTimeout(500);
            }
          }
        } else {
          await scrollMain(340);
          await page.waitForTimeout(1000);
        }
      }
    );

    await scene(
      "d1_04",
      "协作案例二：入职三件事（岗位、权限、回款）",
      "选用最后一个预设任务：系统拆出 3 个独立工作包后先停在人机确认点，绝不未经同意盲目并行。",
      "再看案例库最后一个综合任务：入职三件事，同时核对岗位要求、软件权限变更与银行到账回单。点击启动后，服务端先规划出三个独立工作包并暂停，等待人确认协作方式。",
      "实机录屏 · DeepSeek-V4.1-Flash",
      async () => {
        await selectDemo1Preset(page, smoothClick, "入职三件事：岗位、权限、回款");
        runId7 = await startDemo1Run(page, smoothClick);
        console.log("  [Demo1] Case #7 runId:", runId7);
        await page.waitForTimeout(1000);
      }
    );

    // Wait outside recorded clip until Case #7 pauses at waiting_input (or completes)
    let settled7 = null;
    if (runId7) {
      settled7 = await pollRun(runId7, 170);
      console.log("  [Demo1] Case #7 initial pause:", settled7?.status);
      await page.waitForTimeout(1200);
      if (!(await page.locator('[data-testid="topology-admission"], .task-responsibility').count())) {
        const item7 = page.locator(".unified-task-items button").filter({ hasText: /入职三件事/ }).first();
        if (await item7.count()) {
          await item7.click();
          await page.waitForTimeout(900);
        }
      }
    }

    await scene(
      "d1_05",
      "案例二协作：人工确认多工作包并启动只读执行器",
      "系统展示 3 个独立工作包与 4 份来源，并提供“确认并启动只读执行器”或“改回单 Controller”由人决定。",
      "系统识别出三项任务可并行处理，但在真正调用执行器前主动停下，清晰列出三个工作包与四份只读来源，由人决定确认启动只读执行器，或改回单控制器顺序执行。这里我们点击确认并启动只读执行器，授权系统并行核对。",
      "实机录屏 · DeepSeek-V4.1-Flash（人机协作确认点）",
      async () => {
        const confirmWorkersBtn = page.getByRole("button", { name: /确认并启动|确认并启动只读执行器/ }).first();
        if (await confirmWorkersBtn.count()) {
          await confirmWorkersBtn.scrollIntoViewIfNeeded();
          await page.waitForTimeout(1000);
          await smoothClick(confirmWorkersBtn);
          await page.waitForTimeout(1000);
        } else {
          await scrollMain(300);
          await page.waitForTimeout(1000);
        }
      }
    );

    // Wait outside recorded clip until Case #7 finishes executing workers
    if (runId7 && settled7?.status === "waiting_input") {
      const final7 = await pollRun(runId7, 180, ["completed", "failed", "stopped"]);
      console.log("  [Demo1] Case #7 final status:", final7?.status);
      await page.waitForTimeout(1500);
    }

    await scene(
      "d1_06",
      "案例二协作成果：保留已完成项，单列冲突与缺失来源",
      "岗位 JD 摘录照常完成并附行号；权限冲突与缺失到账回单如实停在人工协作区，不抹去已有成果。",
      "执行完成后可以看到，三项任务中岗位 JD 摘录已附原文行号完成交付；权限冲突停在人工决断区；银行到账回单因资料库缺失被如实标注为缺少来源，绝不用账面余额冒充。切换依据与成果标签页，所有事实与待办清晰留痕，做到有依据才往下做，该停的地方果断停。",
      "实机录屏 · DeepSeek-V4.1-Flash（中段等待已剪短）",
      async () => {
        await scrollMainTop();
        await page.waitForTimeout(700);
        const respSection = page.locator(".task-responsibility").first();
        if (await respSection.count()) {
          await respSection.scrollIntoViewIfNeeded();
          await page.waitForTimeout(1200);
        }
        const evidenceTab = page.getByRole("button", { name: /^依据/ }).first();
        if (await evidenceTab.count()) {
          await smoothClick(evidenceTab);
          await page.waitForTimeout(1200);
          await scrollMain(280);
          await page.waitForTimeout(900);
        }
        const artifactTab = page.getByRole("button", { name: /^成果/ }).first();
        if (await artifactTab.count()) {
          await smoothClick(artifactTab);
          await page.waitForTimeout(1100);
        }
      }
    );

    expect(errors).toEqual([]);
  } finally {
    const vid = page.video();
    await ctx.close();
    await vid.saveAs(srcFile);
    await vid.delete();
  }
  fs.writeFileSync(
    path.join(OUT, "demo1-scenes.json"),
    JSON.stringify({ runId6, runId7, errors, scenes }, null, 2)
  );
}

async function recordDemo2(browser) {
  console.log("=== Recording Demo 2 (Meeting Minutes Split + Streamlined C-MAV v2.1) ===");
  const rawDir = path.join(OUT, "raw-d2");
  fs.mkdirSync(rawDir, { recursive: true });
  const ctx = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    locale: "zh-CN",
    recordVideo: { dir: rawDir, size: { width: 1600, height: 900 } },
  });
  await ctx.addInitScript(CURSOR_INIT);
  const page = await ctx.newPage();
  page.setDefaultTimeout(25000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));

  const origin = Date.now();
  const { now, smoothClick, point, scrollMain, scrollMainTop } = createHelpers(page, origin);
  const scenes = [];
  const srcFile = path.join(OUT, "demo2.webm");

  async function scene(id, title, subtitle, narration, provenance, fn) {
    const start = now();
    if (fn) await fn();
    await page.waitForTimeout(1300);
    const end = now();
    scenes.push({ id, title, subtitle, narration, provenance, source: srcFile, start, end, isMobile: false });
    console.log(`  [Demo2] ${id} ${title}: ${start.toFixed(1)}s -> ${end.toFixed(1)}s`);
  }

  try {
    await page.goto(WEB, { waitUntil: "domcontentloaded" });
    await page.locator(".unified-workbench").waitFor({ state: "visible" });
    await page.waitForTimeout(600);

    await scene(
      "d2_01",
      "会议纪要拆解：载入示例纪要并自动提取待办",
      "在会议待办中展开“从会议纪要拆分待办”，载入周会示例纪要并一键拆出带原文行号的候选待办。",
      "欢迎观看场景二自适应执行与 C-MAV v2.1 核心算法演示。进入 Demo 2 工作区，在会议待办标签页展开从会议纪要拆分待办，点击载入示例纪要加载完整的办公运营周会纪要，再点击拆分待办，系统自动提取出三条带原文出处的候选任务，同时过滤掉无需办理的寒暄与无关议题。",
      "实机录屏 · Demo 2 会议纪要拆分",
      async () => {
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 2 · 自适应执行", exact: true }));
        const todosTab = page.getByRole("tab", { name: /会议待办/ });
        if (await todosTab.count()) await smoothClick(todosTab);
        await page.waitForTimeout(500);
        const minutesSummary = page.locator("details.minutes-intake > summary").first();
        await smoothClick(minutesSummary);
        await page.waitForTimeout(500);
        const loadDemoBtn = page.getByRole("button", { name: "载入示例纪要", exact: true });
        await smoothClick(loadDemoBtn);
        await page.waitForTimeout(1100);
        const splitResp = page.waitForResponse(
          (r) => r.request().method() === "POST" && r.url().includes("/minutes/split"),
          { timeout: 60000 }
        );
        const splitBtn = page.getByRole("button", { name: /拆分待办/ }).first();
        await smoothClick(splitBtn);
        await splitResp;
        await page.waitForTimeout(1100);
      }
    );

    await scene(
      "d2_02",
      "逐项核对纪要出处并启动受控批量执行",
      "每条待办均附纪要原句与勾选开关；确认纳入后启动执行，由零参数不变量门控保护单/多 Agent 路由。",
      "拆分完成后，页面将三条待办及其纪要原句完整摊开供人勾选确认。点击开始执行后，每项待办分别受拓扑准入与零参数不变量门控保护，不盲目并行、也不遗漏任何来源约束。",
      "实机录屏 · Demo 2 会议待办门控执行",
      async () => {
        const firstSource = page.locator("details.todo-source > summary").first();
        if (await firstSource.count()) {
          await smoothClick(firstSource);
          await page.waitForTimeout(900);
        }
        const startBtn = page.getByRole("button", { name: /开始.*待办/ }).first();
        if (await startBtn.count()) {
          await smoothClick(startBtn);
          await page.waitForTimeout(1800);
        }
      }
    );

    await scene(
      "d2_03",
      "真实文档实战：统一视觉与精简结构化布局",
      "切换至真实文档实战：精简冗余文字，以零 LLM OOXML 结构指纹与拓扑图为核心，全程锁定 DeepSeek-V4.1-Flash。",
      "接下来进入核心亮点：OmegaUse-OfficeVal 真实文档实战。页面采用与工作台统一的扁平视觉，精简大段文字，直接以结构标签与协同拓扑图呈现 PPT、Excel 和 Word 高难编辑任务，全程锁定 DeepSeek-V4.1-Flash。",
      "实机录屏 · DeepSeek-V4.1-Flash · OfficeVal 沙箱",
      async () => {
        await scrollMainTop();
        const ovTab = page.getByRole("tab", { name: /真实文档实战/ });
        await smoothClick(ovTab);
        await page.waitForTimeout(800);
        const excelCard = page.locator(".ov-task-pill").filter({ hasText: /Excel/ }).first();
        if (await excelCard.count()) {
          await smoothClick(excelCard);
          await page.waitForTimeout(850);
        }
        const wordCard = page.locator(".ov-task-pill").filter({ hasText: /Word|PDF/ }).first();
        if (await wordCard.count()) {
          await smoothClick(wordCard);
          await page.waitForTimeout(850);
        }
      }
    );

    await scene(
      "d2_04",
      "核心算法一：零参数不变量门控（单路快路径）",
      "打开“单 Agent 放行”实机记录：F01/F02/F03 零违背（v=0），直接放行并跳过后续 2 个 Agent。",
      "来看第一条核心创新：零超参数不变量升级门控。切换至真实落盘的单路放行记录，Worker A 保真优先完成后，纯物理规则校验 F01 交付、F02 保真、F03 收敛全部通过，违背数为零，系统直接快路径放行并跳过 Worker B 与裁判，在 Full-100 上为 69% 的任务省下大量算力。",
      "实机录屏 · 持久化真实运行回放 (ovlive-abc0a08bad)",
      async () => {
        const fastPill = page.locator(".ov-run-tab").filter({ hasText: /单 Agent 放行/ }).first();
        await smoothClick(fastPill);
        await page.waitForTimeout(600);
        await page.locator(".cmav-shell").first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
        const gateTab = page.getByRole("tab", { name: /3\. 零参数门控/ }).first();
        if (await gateTab.count()) await smoothClick(gateTab);
        await page.waitForTimeout(1300);
      }
    );

    await scene(
      "d2_05",
      "核心算法二：C-MAV v2.1 异构 3-Agent 升级核验",
      "切换至“多 Agent”记录：Worker A 保真 + Worker B 完备 + Deep OOXML Diff + Agent 3 视觉仲裁。",
      "当遇到高危或复杂任务触发升级时，C-MAV v2.1 自动扩编为三 Agent 异构协同：Worker A 保真优先与 Worker B 完备优先互补打破共模错误，经零 LLM 深度 OOXML 语义差异引擎锁定改动，再由独立视觉仲裁 Agent 成对择优，单调保障交付不退化。",
      "实机录屏 · 持久化真实运行回放 (ovlive-e55bb3ef52)",
      async () => {
        const multiPill = page.locator(".ov-run-tab").filter({ hasText: /多 Agent/ }).first();
        await smoothClick(multiPill);
        await page.waitForTimeout(600);
        await page.locator(".cmav-shell").first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
        for (const tabRe of [/4b\. Agent 2/, /4c\. Deep OOXML/, /4d\. Agent 3/]) {
          const btn = page.getByRole("tab", { name: tabRe }).first();
          if (await btn.count()) {
            await smoothClick(btn);
            await page.waitForTimeout(950);
          }
        }
      }
    );

    await scene(
      "d2_06",
      "前后渲染对比与 Full-100 实证优势",
      "拓扑图下方直接呈现原稿与交付稿渲染对比；Full-100 仅 0.66× Token 反超强单 Agent +3.23 分。",
      "向下滚动即可直接对比原稿与交付稿的幻灯片渲染效果，并一键下载真实文档。在 Full-100 全集评测中，零参数门控仅用 0.66 倍 Token 达到 42.41 分，反超强单 Agent 3.23 分，全量 C-MAV 达 42.83 分，彻底扭转经典多 Agent 的负收益。",
      "实机录屏 · 持久化真实运行回放 (ovlive-e55bb3ef52)",
      async () => {
        await page.evaluate(() => {
          const el = document.querySelector(".unified-main-scroll");
          if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
          else window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
        });
        await page.waitForTimeout(1800);
      }
    );

    expect(errors).toEqual([]);
  } finally {
    const vid = page.video();
    await ctx.close();
    await vid.saveAs(srcFile);
    await vid.delete();
  }
  fs.writeFileSync(path.join(OUT, "demo2-scenes.json"), JSON.stringify({ errors, scenes }, null, 2));
}

async function openDemo3Level(page, wb, smoothClick, levelRe) {
  await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
  await smoothClick(page.getByRole("button", { name: "Demo 3 · 人机共驾", exact: true }));
  await smoothClick(wb.getByRole("button", { name: levelRe }).first());
  await smoothClick(wb.getByRole("button", { name: "启动 Control Loop", exact: true }));
  await page.waitForTimeout(850);
}

async function recordDemo3(browser) {
  console.log("=== Recording Demo 3 (Full L1-L5 + Mobile 390x844) ===");
  const rawDir = path.join(OUT, "raw-d3");
  fs.mkdirSync(rawDir, { recursive: true });
  const ctx = await browser.newContext({
    viewport: { width: 1600, height: 900 },
    locale: "zh-CN",
    recordVideo: { dir: rawDir, size: { width: 1600, height: 900 } },
  });
  await ctx.addInitScript(CURSOR_INIT);
  const page = await ctx.newPage();
  page.setDefaultTimeout(25000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));

  const origin = Date.now();
  const { now, smoothClick, point, scrollMainTop } = createHelpers(page, origin);
  const scenes = [];
  const srcFile = path.join(OUT, "demo3.webm");
  const mobileSrc = path.join(OUT, "demo3-mobile.webm");

  async function scene(id, title, subtitle, narration, provenance, fn) {
    const start = now();
    if (fn) await fn();
    await page.waitForTimeout(1200);
    const end = now();
    scenes.push({ id, title, subtitle, narration, provenance, source: srcFile, start, end, isMobile: false });
    console.log(`  [Demo3] ${id} ${title}: ${start.toFixed(1)}s -> ${end.toFixed(1)}s`);
  }

  try {
    await page.goto(WEB, { waitUntil: "domcontentloaded" });
    await page.locator(".unified-workbench").waitFor({ state: "visible" });
    await page.waitForTimeout(500);
    const wb = page.locator(".unified-workbench");

    await scene(
      "d3_01",
      "L1 静默放行：自动整理且支持一键撤销",
      "L1 仅整理个人文本副本且完全可逆：静默完成不打扰，随时可一键撤销恢复原样。",
      "欢迎观看场景三人机共驾全等级演示。系统按五因子规则将办公动作划分为 L1 到 L5 五个风险等级。先看 L1 级新员工入职备忘整理，由于仅改动个人副本且完全可逆，系统直接静默完成，点击撤销此次整理即可无损恢复原样。",
      "实机录屏 · L1 静默放行 (AL4)",
      async () => {
        await openDemo3Level(page, wb, smoothClick, /^L1/);
        const undoBtn = wb.getByRole("button", { name: "撤销此次整理", exact: true });
        if (await undoBtn.count()) {
          await smoothClick(undoBtn);
          await page.waitForTimeout(900);
        }
      }
    );

    await scene(
      "d3_02",
      "L2 摘录草稿：对照原文核对并确认采用",
      "L2 逐字摘录生成内部草稿，保留原文供核对；可修订草稿，确认采用后正式完结，不再无限等待。",
      "接着看 L2 级岗位要求摘录。系统逐字摘录生成内部草稿，并在下方保留原文对照。核对无误后点击确认采用这份草稿，状态随即收敛为结果已记录、草稿已采用，形成清晰的收口闭环。",
      "实机录屏 · L2 草稿核对与采用 (AL2)",
      async () => {
        await openDemo3Level(page, wb, smoothClick, /^L2/);
        await page.waitForTimeout(700);
        const acceptBtn = wb.getByRole("button", { name: "确认采用这份草稿", exact: true });
        await expect(acceptBtn).toBeVisible();
        await smoothClick(acceptBtn);
        await expect(wb.locator(".office-action-state")).toContainText("草稿已采用");
        await page.waitForTimeout(900);
      }
    );

    await scene(
      "d3_03",
      "L3 影响同事：普通确认后创建测试任务",
      "L3 涉及内部同事协作：启动后停在待确认状态，核对负责人与截止日期后一键确认创建。",
      "第三档 L3 级任务会落到内部同事名下。启动后系统不会擅自创建，而是停在待你确认状态，摊开负责人王工与截止日期；核对后点击确认创建测试任务，生成隔离测试回执。",
      "实机录屏 · L3 内部协作确认 (AL3)",
      async () => {
        await openDemo3Level(page, wb, smoothClick, /^L3/);
        const confirmBtn = wb.getByRole("button", { name: "确认创建测试任务", exact: true });
        await expect(confirmBtn).toBeVisible();
        await smoothClick(confirmBtn);
        await wb.locator(".office-action-receipt").scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
      }
    );

    await scene(
      "d3_04",
      "L4 高风险外发：Risk Lens 强确认与改版防误签",
      "L4 外部发件需三项逐项强确认；修改收件人升级至第 2 版后旧勾选自动清空，重勾后登记隔离回执。",
      "第四档 L4 级对外发件影响不可逆。Risk Lens 完整摊开五因子风险判定，必须逐项勾选对象、内容与影响三项核对。若此时点击修改内容更换收件人并保存为第 2 版，旧勾选会立刻清空锁定提交；对第 2 版重新逐项勾选后，才能登记严格绑定新版本的测试回执。",
      "实机录屏 · L4 强确认与版本防误签 (AL3)",
      async () => {
        await openDemo3Level(page, wb, smoothClick, /^L4/);
        const facts = wb.locator(".office-check-facts");
        await facts.scrollIntoViewIfNeeded();
        for (const b of await facts.getByRole("checkbox").all()) {
          await smoothClick(b);
        }
        await smoothClick(wb.getByRole("button", { name: "修改内容", exact: true }));
        await wb.getByLabel("办理对象").selectOption("client-review");
        await wb.getByLabel("事项内容").fill("交付范围只含本次评审材料。\n请核对清单后回复。");
        await page.waitForTimeout(500);
        await smoothClick(wb.getByRole("button", { name: "更新内容并重新核对", exact: true }));
        await expect(wb.getByText("逐项核对 · 第 2 版")).toBeVisible();
        await facts.scrollIntoViewIfNeeded();
        await page.waitForTimeout(800);
        for (const b of await facts.getByRole("checkbox").all()) {
          await smoothClick(b);
        }
        await smoothClick(wb.getByRole("button", { name: "确认登记测试发件", exact: true }));
        await wb.locator(".office-action-receipt").scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
      }
    );

    // Pre-navigate to Demo 3 entry before recording d3_05 so L5 selection + red-card denial fill the entire scene!
    await scrollMainTop();
    await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
    await smoothClick(page.getByRole("button", { name: "Demo 3 · 人机共驾", exact: true }));
    await page.waitForTimeout(400);

    await scene(
      "d3_05",
      "L5 越权红牌拦截：确认也不能放行",
      "L5 含越权承诺（最低价、无须审批）：服务端直接红牌拒绝，不提供任何确认按钮，仅可下载人工处理说明。",
      "最高档 L5 级动作包含越权薪资承诺与无须审批字样，直接命中制度红线。选中 L5 并启动后，服务端当场红牌阻断，显示受限未执行与五因子无权依据，页面不提供任何确认按钮，仅支持下载人工处理说明转交有权人员审批。",
      "实机录屏 · L5 受限红牌拦截 (AL2)",
      async () => {
        await smoothClick(wb.getByRole("button", { name: /^L5/ }).first());
        await page.waitForTimeout(900);
        await smoothClick(wb.getByRole("button", { name: "启动 Control Loop", exact: true }));
        const stateBox = wb.locator(".office-action-state").first();
        await expect(stateBox).toContainText("受限未执行");
        await scrollMainTop();
        await page.waitForTimeout(500);
        await point(stateBox);
        await page.waitForTimeout(1400);
        const handoffBtn = wb.getByRole("button", { name: "下载人工处理说明", exact: true });
        if (await handoffBtn.count()) {
          await handoffBtn.scrollIntoViewIfNeeded();
          await page.waitForTimeout(600);
          await point(handoffBtn);
          await page.waitForTimeout(2600);
        } else {
          await page.waitForTimeout(2600);
        }
      }
    );

    expect(errors).toEqual([]);
  } finally {
    const vid = page.video();
    await ctx.close();
    await vid.saveAs(srcFile);
    await vid.delete();
  }

  // Mobile 390x844 segment
  console.log("  [Demo3] Recording Mobile 390x844 view...");
  const mRawDir = path.join(OUT, "raw-d3-mobile");
  fs.mkdirSync(mRawDir, { recursive: true });
  const mCtx = await browser.newContext({
    viewport: { width: 390, height: 844 },
    locale: "zh-CN",
    recordVideo: { dir: mRawDir, size: { width: 390, height: 844 } },
  });
  await mCtx.addInitScript(CURSOR_INIT);
  const mPage = await mCtx.newPage();
  mPage.setDefaultTimeout(25000);
  const mOrigin = Date.now();
  const mNow = () => (Date.now() - mOrigin) / 1000;
  let mobileOverflow = 0;

  try {
    await mPage.goto(WEB, { waitUntil: "networkidle" });
    await mPage.waitForTimeout(500);
    const mStart = mNow();
    const anotherBtn = mPage.getByRole("button", { name: "办理另一件事项", exact: true });
    if (await anotherBtn.count()) {
      await anotherBtn.click();
      await mPage.waitForTimeout(400);
    } else {
      const navToggle = mPage.getByRole("button", { name: "展开工作区导航" });
      if (await navToggle.count()) {
        await navToggle.click();
        await mPage.waitForTimeout(400);
      }
      const newBtn = mPage.getByRole("button", { name: "新建任务", exact: true });
      if (await newBtn.count()) await newBtn.click();
      await mPage.waitForTimeout(300);
      await mPage.getByRole("button", { name: "Demo 3 · 人机共驾", exact: true }).click();
      await mPage.waitForTimeout(400);
    }
    const mWb = mPage.locator(".unified-workbench");
    await mWb.getByRole("button", { name: /^L4/ }).first().click();
    await mPage.waitForTimeout(400);
    await mWb.getByRole("button", { name: "启动 Control Loop", exact: true }).click();
    await mPage.waitForTimeout(1000);
    mobileOverflow = await mPage.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    console.log("  [Demo3] Mobile horizontal overflow:", mobileOverflow);
    expect(mobileOverflow).toBeLessThanOrEqual(0);
    await mPage.evaluate(() => window.scrollBy({ top: 360, behavior: "smooth" }));
    await mPage.waitForTimeout(1500);
    await mPage.evaluate(() => window.scrollBy({ top: 380, behavior: "smooth" }));
    await mPage.waitForTimeout(1500);
    const mEnd = mNow();
    scenes.push({
      id: "d3_06",
      title: "移动办公适配：390px 完整保留决策信息",
      subtitle: "手机端（390×844）零横向溢出，完整保留收件对象、正文、五因子判定与三项必勾核对。",
      narration:
        "最后展示移动办公适配。在 390 像素宽度的手机屏幕上，页面零横向溢出，收件对象、正文内容、五因子判定依据与三项必勾核对完整保留，让用户在移动场景下同样看得清、判得准、放心确认。",
      provenance: "实机录屏 · 移动端 390×844 适配实测",
      source: mobileSrc,
      start: mStart,
      end: mEnd,
      isMobile: true,
    });
  } finally {
    const mVid = mPage.video();
    await mCtx.close();
    await mVid.saveAs(mobileSrc);
    await mVid.delete();
  }

  fs.writeFileSync(
    path.join(OUT, "demo3-scenes.json"),
    JSON.stringify({ errors, mobileOverflow, scenes }, null, 2)
  );
}

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const target = (process.argv[2] || "all").toLowerCase();
  const browser = await chromium.launch({ channel: "msedge", headless: true });
  try {
    if (target === "all" || target === "demo1") await recordDemo1(browser);
    if (target === "all" || target === "demo2") await recordDemo2(browser);
    if (target === "all" || target === "demo3") await recordDemo3(browser);
  } finally {
    await browser.close();
  }
  console.log("Recording complete:", target);
}

main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
