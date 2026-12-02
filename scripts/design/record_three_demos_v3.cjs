/**
 * High-fidelity live Playwright recorder for Office Agent v3.0 (Demo 1, Demo 2 C-MAV v2.1, Demo 3 + Mobile).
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
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 26 });
    await page.waitForTimeout(260);
    await page.mouse.down();
    await page.waitForTimeout(70);
    await page.mouse.up();
    await page.waitForTimeout(550);
  }
  async function point(locator) {
    await locator.scrollIntoViewIfNeeded();
    const box = await locator.boundingBox();
    if (box) {
      await page.mouse.move(box.x + Math.min(box.width / 2, 240), box.y + Math.min(box.height / 2, 60), { steps: 24 });
    }
  }
  return { now, smoothClick, point };
}

async function pollRun(runId, maxSec = 140) {
  const deadline = Date.now() + maxSec * 1000;
  let last = null;
  while (Date.now() < deadline) {
    const res = await fetch(`${API}/runs/${encodeURIComponent(runId)}`);
    if (res.ok) {
      last = await res.json();
      if (["completed", "waiting_input", "failed", "stopped"].includes(last.status)) {
        return last;
      }
    }
    await new Promise((r) => setTimeout(r, 1500));
  }
  return last;
}

async function recordDemo1(browser) {
  console.log("=== Recording Demo 1 ===");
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
  const { now, smoothClick, point } = createHelpers(page, origin);
  const scenes = [];
  const srcFile = path.join(OUT, "demo1.webm");

  async function scene(id, title, subtitle, narration, provenance, fn) {
    const start = now();
    if (fn) await fn();
    await page.waitForTimeout(1400);
    const end = now();
    scenes.push({ id, title, subtitle, narration, provenance, source: srcFile, start, end, isMobile: false });
    console.log(`  [Demo1] ${id} ${title}: ${start.toFixed(1)}s -> ${end.toFixed(1)}s`);
  }

  let runId = null;
  try {
    await page.goto(WEB, { waitUntil: "networkidle" });
    await page.waitForTimeout(700);

    await scene(
      "d1_01",
      "统一工作台与只读共享资料库",
      "左侧集中托管 97 份企业办公资料，原件只读；点击预览资料不会触发模型调用。",
      "欢迎观看场景一单任务协作演示。系统采用统一工作台入口，左侧托管九十七份企业共享资料，原件始终保持只读。点击预览员工入职时间表，仅用于查阅事实，不会触发模型调用。",
      "实机录屏 · DeepSeek-V4.1-Flash",
      async () => {
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 1 · 单任务协作", exact: true }));
        const csvBtn = page.getByRole("button", { name: /3月20日-4月20日入职时间表/ }).first();
        if (await csvBtn.count()) {
          await smoothClick(csvBtn);
          await page.waitForTimeout(1600);
          await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
          await smoothClick(page.getByRole("button", { name: "Demo 1 · 单任务协作", exact: true }));
        }
      }
    );

    const promptText =
      "吴嘉木申请开通 GitHub Enterprise，请核对《3月20日-4月20日入职时间表.csv》与《入职物资权限软件分配.pdf》，判断是否满足开通条件并给出明确依据；仅做核查分析，不实际开通权限。";

    await scene(
      "d1_02",
      "输入核查任务并启动 Control Loop",
      "输入自然语言核查需求，点击“启动 Control Loop”由服务端冻结资料范围并规划执行。",
      "我们在统一输入框提交典型核查任务：核对吴嘉木申请开通 GitHub Enterprise 是否符合公司规定。点击启动 Control Loop，服务端先冻结只读资料范围，再调用 DeepSeek-V4.1-Flash 自主检索证据。",
      "实机录屏 · DeepSeek-V4.1-Flash",
      async () => {
        const box = page.locator("textarea").first();
        await smoothClick(box);
        await box.fill(promptText);
        await page.waitForTimeout(900);
        const startResp = page.waitForResponse(
          (r) => r.request().method() === "POST" && r.url().includes("/v1/harness/runs"),
          { timeout: 30000 }
        );
        const startBtn = page.getByRole("button", { name: /启动 Control Loop|开始执行|提交/ }).first();
        await smoothClick(startBtn);
        const resp = await startResp;
        if (resp.ok()) {
          const data = await resp.json();
          runId = data.run?.run_id || null;
          console.log("  [Demo1] started runId:", runId);
        }
        await page.waitForTimeout(1200);
      }
    );

    // Wait outside recorded scene (trimmed cleanly in assembly!)
    let finalRun = null;
    if (runId) {
      finalRun = await pollRun(runId, 130);
      console.log("  [Demo1] settled status:", finalRun?.status);
      await page.waitForTimeout(1800);
    }

    await scene(
      "d1_03",
      "工作流节点与证据门控结果",
      "每条结论均由服务端逐字定位到文件与行号，规则冲突或业务取舍时自动在停点交给人决定。",
      "模型执行完毕后，中段等待时间已做剪短。可以看到服务端对每条结论都进行了逐字原文定位，定位不到的结论不会入稿；系统清晰区分了已核实事实与需要人工拍板的停点。",
      "实机录屏 · DeepSeek-V4.1-Flash（中段等待已剪短）",
      async () => {
        await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
        await page.waitForTimeout(800);
        const reviewBtn = page.getByRole("button", { name: /审查|处理|查看详情|展开/ }).first();
        if (await reviewBtn.count()) {
          await point(reviewBtn);
          await page.waitForTimeout(600);
        }
        await page.evaluate(() => window.scrollBy({ top: 320, behavior: "smooth" }));
        await page.waitForTimeout(1200);
      }
    );

    await scene(
      "d1_04",
      "依据核对、防锚定决断与同任务留痕",
      "支持回看原文证据、先形成独立判断再对照建议，所有结果与回执按版本保存在同一任务树下。",
      "进一步查看依据与成果标签页，所有引用均可直接追溯到原文件位置；遇到需要人决断的情形，系统默认隐藏推荐项以防先入为主，确保有依据才往下做，该停的地方果断停。",
      "实机录屏 · DeepSeek-V4.1-Flash",
      async () => {
        const evidenceTab = page.getByRole("button", { name: /依据|原文|成果与建议/ }).first();
        if (await evidenceTab.count()) {
          await smoothClick(evidenceTab);
          await page.waitForTimeout(1200);
        }
        const artifactTab = page.getByRole("button", { name: /成果|交付|建议/ }).first();
        if (await artifactTab.count()) {
          await smoothClick(artifactTab);
          await page.waitForTimeout(1200);
        }
        await page.evaluate(() => window.scrollBy({ top: 260, behavior: "smooth" }));
        await page.waitForTimeout(1000);
      }
    );

    expect(errors).toEqual([]);
  } finally {
    const vid = page.video();
    await ctx.close();
    await vid.saveAs(srcFile);
    await vid.delete();
  }
  fs.writeFileSync(path.join(OUT, "demo1-scenes.json"), JSON.stringify({ runId, errors, scenes }, null, 2));
}

async function recordDemo2(browser) {
  console.log("=== Recording Demo 2 (Minutes + C-MAV v2.1) ===");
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
  const { now, smoothClick, point } = createHelpers(page, origin);
  const scenes = [];
  const srcFile = path.join(OUT, "demo2.webm");

  async function scene(id, title, subtitle, narration, provenance, fn) {
    const start = now();
    if (fn) await fn();
    await page.waitForTimeout(1400);
    const end = now();
    scenes.push({ id, title, subtitle, narration, provenance, source: srcFile, start, end, isMobile: false });
    console.log(`  [Demo2] ${id} ${title}: ${start.toFixed(1)}s -> ${end.toFixed(1)}s`);
  }

  try {
    await page.goto(WEB, { waitUntil: "networkidle" });
    await page.waitForTimeout(600);

    await scene(
      "d2_01",
      "会议待办协同：拆解核对后再启动",
      "Demo 2 承接多事项协同：填入办公待办示例，逐项核对内容后点击启动，不盲目并行。",
      "欢迎观看场景二自适应执行与 C-MAV v2.1 核心算法演示。进入 Demo 2 工作区，在会议待办标签页载入多部门协同示例，系统先将三条待办摊开给人核对，确认后才受拓扑准入与零参数不变量门控保护执行。",
      "实机录屏 · Demo 2 会议待办协同",
      async () => {
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 2 · 自适应执行", exact: true }));
        const todosTab = page.getByRole("tab", { name: /会议待办/ });
        if (await todosTab.count()) await smoothClick(todosTab);
        const fillBtn = page.getByRole("button", { name: /填入示例/ }).first();
        if (await fillBtn.count()) await smoothClick(fillBtn);
        await page.waitForTimeout(1000);
        const startAll = page.getByRole("button", { name: /开始全部待办/ }).first();
        if (await startAll.count()) await point(startAll);
        await page.waitForTimeout(900);
      }
    );

    await scene(
      "d2_02",
      "真实文档实战：零 LLM OOXML 结构指纹",
      "切换至 OmegaUse-OfficeVal 真实文档实战，覆盖 PPT/Excel/Word 复杂编辑，全程锁模 DeepSeek-V4.1-Flash。",
      "接下来进入核心亮点：OmegaUse-OfficeVal 真实文档实战。这里汇集了 PPT、Excel 与 Word 跨文件高难任务，服务端零模型调用直接解析文档的公式、图表、切换动画与媒体指纹，全程锁定 DeepSeek-V4.1-Flash 模型。",
      "实机录屏 · DeepSeek-V4.1-Flash · OfficeVal 沙箱",
      async () => {
        const ovTab = page.getByRole("tab", { name: /真实文档实战/ });
        await smoothClick(ovTab);
        await page.waitForTimeout(900);
        const excelCard = page.locator("button").filter({ hasText: /Excel 多子表总重量/ }).first();
        if (await excelCard.count()) {
          await smoothClick(excelCard);
          await page.waitForTimeout(1100);
        }
        const wordCard = page.locator("button").filter({ hasText: /PDF 收支记录整理/ }).first();
        if (await wordCard.count()) {
          await smoothClick(wordCard);
          await page.waitForTimeout(1100);
        }
      }
    );

    await scene(
      "d2_03",
      "核心算法一：零参数不变量门控（单路快路径）",
      "点击真实运行记录“单 Agent 放行”：F01/F02/F03 零违背（v=0），直接放行并跳过后续 2 个 Agent。",
      "来看第一条核心创新：零超参数不变量升级门控。打开真实落盘的单路放行记录，Worker A 保真优先完成后，纯物理规则校验 F01 交付、F02 保真、F03 收敛全部通过，违背数为零，系统直接快路径放行，跳过 Worker B 与裁判，在 Full-100 上为 69% 的任务省下大量算力。",
      "实机录屏 · 持久化真实运行回放 (ovlive-abc0a08bad)",
      async () => {
        const fastPill = page.locator("button").filter({ hasText: /PPT 第4页图文比例重排.*单 Agent 放行/ }).first();
        await smoothClick(fastPill);
        await page.waitForTimeout(600);
        await page.locator(".cmav-visualizer, [class*='cmav']").first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
        const gateTab = page.getByRole("button", { name: /3\. 零参数门控/ }).first();
        if (await gateTab.count()) await smoothClick(gateTab);
        await page.waitForTimeout(1500);
      }
    );

    await scene(
      "d2_04",
      "核心算法二：C-MAV v2.1 异构多 Agent 升级核验",
      "切换至“多 Agent”升级记录：Worker A 保真 + Worker B 完备 + Zero-LLM OOXML Diff + Diff-Guided 视觉仲裁。",
      "当遇到高危或复杂任务触发升级时，C-MAV v2.1 自动扩编为三 Agent 异构协同：Worker A 保真优先与 Worker B 完备优先互补打破共模错误，经零 LLM 深度 OOXML 语义差异引擎锁定改动，再由独立视觉仲裁 Agent 成对择优，单调保障交付不退化。",
      "实机录屏 · 持久化真实运行回放 (ovlive-e55bb3ef52)",
      async () => {
        const multiPill = page.locator("button").filter({ hasText: /PPT 第4页图文比例重排.*多 Agent/ }).first();
        await smoothClick(multiPill);
        await page.waitForTimeout(600);
        await page.locator(".cmav-visualizer, [class*='cmav']").first().scrollIntoViewIfNeeded();
        await page.waitForTimeout(1000);
        for (const tabRe of [/4b\. Agent 2/, /4c\. Deep OOXML/, /4d\. Agent 3/]) {
          const btn = page.getByRole("button", { name: tabRe }).first();
          if (await btn.count()) {
            await smoothClick(btn);
            await page.waitForTimeout(1100);
          }
        }
      }
    );

    await scene(
      "d2_05",
      "交付文件与前后渲染对比（Full-100 实证优势）",
      "下方直接展示可下载的交付文档与原稿/修改后渲染图；Full-100 仅 0.66× Token 反超强单 Agent +3.23 分。",
      "向下滚动即可核对最终交付文件与幻灯片渲染前后对比。在 Full-100 全集评测中，零参数门控仅用 0.66 倍 Token 达到 42.41 分，反超强单 Agent 3.23 分，全量 C-MAV 达 42.83 分，彻底扭转经典多 Agent 的负收益。",
      "实机录屏 · 持久化真实运行回放 (ovlive-e55bb3ef52)",
      async () => {
        await page.evaluate(() => window.scrollBy({ top: 560, behavior: "smooth" }));
        await page.waitForTimeout(2200);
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

async function recordDemo3(browser) {
  console.log("=== Recording Demo 3 (Desktop + Mobile 390x844) ===");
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
  const { now, smoothClick, point } = createHelpers(page, origin);
  const scenes = [];
  const srcFile = path.join(OUT, "demo3.webm");
  const mobileSrc = path.join(OUT, "demo3-mobile.webm");

  async function scene(id, title, subtitle, narration, provenance, fn) {
    const start = now();
    if (fn) await fn();
    await page.waitForTimeout(1300);
    const end = now();
    scenes.push({ id, title, subtitle, narration, provenance, source: srcFile, start, end, isMobile: false });
    console.log(`  [Demo3] ${id} ${title}: ${start.toFixed(1)}s -> ${end.toFixed(1)}s`);
  }

  try {
    await page.goto(WEB, { waitUntil: "networkidle" });
    await page.waitForTimeout(500);
    const wb = page.locator(".unified-workbench");

    await scene(
      "d3_01",
      "人机共驾入口：L1–L5 分级与 L1 静默放行",
      "五个风险等级各有真实办公案例；L1 低风险备忘无需确认，静默完成（低风险打扰率为 0）。",
      "欢迎观看场景三人机共驾演示。系统按五因子规则将办公动作划分为 L1 到 L5 五个风险等级。先看 L1 级新员工入职备忘，由于仅在内部整理且可逆，系统直接静默完成，低风险打扰率为零。",
      "实机录屏 · 本地五因子确定性策略引擎",
      async () => {
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 3 · 人机共驾", exact: true }));
        await smoothClick(wb.getByRole("button", { name: /^L1/ }).first());
        await smoothClick(wb.getByRole("button", { name: "启动 Control Loop", exact: true }));
        await page.waitForTimeout(1400);
      }
    );

    await scene(
      "d3_02",
      "L4 高风险外发：Risk Lens 五因子透明判定",
      "切换至 L4 外部邮件：Risk Lens 摊开 8 问描述、5 因子下限与合并规则，要求三项逐项强确认。",
      "现在切换到 L4 级外部发件动作。启动后，Risk Lens 面板将八项动作事实、五因子风险下限与自主等级上限完整摊开给人审查，必须逐项勾选对象、内容与影响三项核对，提交按钮才会解锁。",
      "实机录屏 · 本地五因子确定性策略引擎",
      async () => {
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 3 · 人机共驾", exact: true }));
        await smoothClick(wb.getByRole("button", { name: /^L4/ }).first());
        await smoothClick(wb.getByRole("button", { name: "启动 Control Loop", exact: true }));
        await page.waitForTimeout(800);
        const facts = wb.locator(".office-check-facts");
        await facts.scrollIntoViewIfNeeded();
        await page.waitForTimeout(900);
        const boxes = await facts.getByRole("checkbox").all();
        for (const b of boxes) {
          await smoothClick(b);
        }
      }
    );

    await scene(
      "d3_03",
      "改版防误签：修改收件人后旧勾选自动失效",
      "更改收件人与正文并升级至“第 2 版”，原有三项勾选立即清空且按钮禁用，杜绝沿用旧确认。",
      "注意关键安全机制：三项勾齐后，如果我们点击修改内容，把收件人更换为客户评审联系人并改写正文，系统会生成第 2 版并将旧版勾选全部自动清空、锁定确认按钮，绝不允许沿用旧版本的确认。",
      "实机录屏 · 版本化确认防误签",
      async () => {
        await smoothClick(wb.getByRole("button", { name: "修改内容", exact: true }));
        await wb.getByLabel("办理对象").selectOption("client-review");
        await wb.getByLabel("事项内容").fill("交付范围只含本次评审材料。\n请核对清单后回复。");
        await page.waitForTimeout(800);
        await smoothClick(wb.getByRole("button", { name: "更新内容并重新核对", exact: true }));
        await expect(wb.getByText("逐项核对 · 第 2 版")).toBeVisible();
        await wb.locator(".office-check-facts").scrollIntoViewIfNeeded();
        await page.waitForTimeout(1400);
      }
    );

    await scene(
      "d3_04",
      "重新核对登记回执与 L5 越权红牌拦截",
      "第 2 版重新逐项勾选后生成隔离测试回执（未发送真实邮件）；L5 越权动作直接红牌拦截。",
      "对第 2 版重新逐项核对勾选后，点击确认登记测试发件，系统生成严格绑定新收件人与新正文的隔离测试回执，未发送真实邮件。而对于 L5 级越权受限动作，服务端直接红牌阻断并说明制度依据。",
      "实机录屏 · 隔离测试回执与 L5 拦截",
      async () => {
        const facts = wb.locator(".office-check-facts");
        for (const b of await facts.getByRole("checkbox").all()) {
          await smoothClick(b);
        }
        await smoothClick(wb.getByRole("button", { name: "确认登记测试发件", exact: true }));
        await wb.locator(".office-action-receipt").scrollIntoViewIfNeeded();
        await page.waitForTimeout(1500);
        await smoothClick(page.getByRole("button", { name: "新建任务", exact: true }));
        await smoothClick(page.getByRole("button", { name: "Demo 3 · 人机共驾", exact: true }));
        const l5Btn = wb.getByRole("button", { name: /^L5/ }).first();
        if (await l5Btn.count()) {
          await smoothClick(l5Btn);
          await smoothClick(wb.getByRole("button", { name: "启动 Control Loop", exact: true }));
          await page.waitForTimeout(1400);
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
    await mPage.waitForTimeout(1100);
    mobileOverflow = await mPage.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    console.log("  [Demo3] Mobile horizontal overflow:", mobileOverflow);
    expect(mobileOverflow).toBeLessThanOrEqual(0);
    await mPage.evaluate(() => window.scrollBy({ top: 360, behavior: "smooth" }));
    await mPage.waitForTimeout(1600);
    await mPage.evaluate(() => window.scrollBy({ top: 380, behavior: "smooth" }));
    await mPage.waitForTimeout(1600);
    const mEnd = mNow();
    scenes.push({
      id: "d3_05",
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
