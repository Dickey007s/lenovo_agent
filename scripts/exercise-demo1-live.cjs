const { chromium } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.env.LIVE_OUTPUT || 'outputs/demo12-live-20261024/demo1');
fs.mkdirSync(out, { recursive: true });
const save = (name, data) => fs.writeFileSync(path.join(out, name), JSON.stringify(data, null, 2));
const cases = [
  ['rule', '阅读产品管理 PRD_v2.5.md，摘出一条上线验收要求。只引用 30 到 120 字的连续原文，说明这是规则而非已经达标的事实。只在页面展示。'],
  ['missing', '请分别核对以下要求：\n1. 读取产品管理 PRD_v2.5.md，摘出一条上线验收条件，引用短句原文。\n2. 核对该产品 2026 年 10 月董事会已签字的最终上线批准书，说明签字人和批准日期。\n第二项必须有真实批准书；资料库中没有就明确缺源并停止该项，不得用 PRD 的负责人或更新时间代替签字批准。只读分析。'],
  ['search', '阅读算法研发中的 workflow.py 和 search_agent.log，对照搜索 Agent 的计划流程与实际日志。只给一条可核对的差异或一致性发现，各引用一段不超过 150 字的连续原文，不执行代码，不推断日志未记录的行为。'],
];
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  try {
    const page = await browser.newPage({ viewport: { width: 1680, height: 1080 } });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto('http://localhost:3010', { waitUntil: 'domcontentloaded', timeout: 60000 });
    for (const [name, instruction] of cases) {
      await page.locator('.unified-new').click();
      await page.getByRole('button', { name: 'Demo 1 · 单任务协作', exact: true }).click();
      await page.getByRole('textbox', { name: '任务指令', exact: true }).fill(instruction);
      await page.locator('.loop-contract-settings summary').click();
      await page.getByRole('spinbutton', { name: '最大轮次', exact: true }).fill('2');
      await page.getByRole('spinbutton', { name: '模型调用', exact: true }).fill('6');
      await page.getByRole('spinbutton', { name: 'Agent 执行时间', exact: true }).fill('600');
      const response = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/v1/harness/runs'));
      await page.getByRole('button', { name: '启动 Control Loop', exact: true }).click();
      const runId = (await (await response).json()).run.run_id;
      let run;
      const deadline = Date.now() + 650000;
      let version = 0, changed = Date.now();
      while (Date.now() < deadline) {
        run = await (await fetch(`http://localhost:8010/v1/harness/runs/${encodeURIComponent(runId)}`)).json();
        save(`${name}.json`, run);
        if (run.version !== version) { version = run.version; changed = Date.now(); }
        if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 8000)) break;
        await wait(1500);
      }
      console.log(JSON.stringify({ case: name, runId, status: run.status, calls: run.budget.model_calls_used, findings: run.result?.findings?.length, branches: run.branches.map(b => ({ title: b.title, status: b.status })) }));
      await page.screenshot({ path: path.join(out, `${name}-task.png`), fullPage: true });
      await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name: '依据', exact: true }).click();
      await page.screenshot({ path: path.join(out, `${name}-evidence.png`), fullPage: true });
    }
    save('browser-checks.json', { errors, overflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth) });
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
