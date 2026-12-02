const fs = require('node:fs');
const path = require('node:path');
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const ts = require('../apps/web/node_modules/typescript');
const root = path.resolve(__dirname, '..');
const folder = path.join(root, 'docs/showcase/office-agent-20261024');
const out = path.resolve(root, process.env.SHOWCASE_OUTPUT_DIR || 'outputs/showcase-live-20261024');
const app = process.env.SHOWCASE_WEB_URL || 'http://localhost:3000';
const api = process.env.SHOWCASE_API_URL || 'http://localhost:8000/v1/harness';
const viewport = { width: 1920, height: 1200 };
fs.mkdirSync(out, { recursive: true });
const save = (name, value) => fs.writeFileSync(path.join(out, name), JSON.stringify(value, null, 2));
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
// Read only the exported example declaration, not React code or test fixtures.
function examples(file, name) {
  const source = ts.createSourceFile(file, fs.readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true);
  const statement = source.statements.find(s => ts.isVariableStatement(s) && s.declarationList.declarations.some(d => d.name.getText(source) === name));
  const code = ts.transpileModule(ts.createPrinter().printNode(ts.EmitHint.Unspecified, statement, source), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const target = {}; new Function('exports', code)(target); return target[name];
}
const office = examples(path.join(root, 'apps/web/app/task-journey.tsx'), 'OFFICE_EXAMPLES');
const todos = examples(path.join(root, 'apps/web/app/todo-batch.tsx'), 'OFFICE_TODO_SETS')[2].instructions;
async function readRun(id) {
  const response = await fetch(`${api}/runs/${encodeURIComponent(id)}`);
  if (!response.ok) throw Error(`Run read ${response.status}`);
  return response.json();
}
function resultNote(run) {
  const result = run.result || run.artifact_versions.at(-1);
  const missing = run.plan?.uncovered_requirements?.length || 0;
  return `本次实际形成 ${result?.findings?.length || 0} 条分析，使用 ${run.budget.model_calls_used} 次模型调用。${missing ? `另有 ${missing} 项缺少来源。` : ''}引用定位不等于业务批准。`;
}
(async () => {
  const browser = await chromium.launch({ channel: 'msedge' });
  const page = await browser.newPage({ viewport });
  const errors = [], posts = [], cases = process.env.SHOWCASE_PART && fs.existsSync(path.join(folder, 'cases.js')) ? require(path.join(folder, 'cases.js')) : [];
  page.on('pageerror', e => errors.push(e.message));
  page.on('request', r => { if (r.method() === 'POST') posts.push({ url: r.url(), body: r.postDataJSON() }); });
  page.setDefaultTimeout(20000);
  async function shot(item, title, copy, focus) {
    if (focus) await focus.scrollIntoViewIfNeeded();
    else await page.locator('.unified-main-scroll').evaluate(el => el.scrollTo(0, 0));
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(folder, 'images', `${item.id}-${item.steps.length + 1}.png`), animations: 'disabled' });
    item.steps.push([title, copy]);
  }
  async function view(name) {
    await page.getByRole('navigation', { name: '工作区视图' }).getByRole('button', { name, exact: true }).click();
  }
  async function settle(id, name, during) {
    let version = -1, changed = Date.now(), captured = false, run;
    const deadline = Date.now() + 660000;
    while (Date.now() < deadline) {
      run = await readRun(id); save(`${name}.json`, run);
      if (run.version !== version) { version = run.version; changed = Date.now(); }
      if (!captured && during && run.plan && !['completed', 'failed', 'stopped', 'waiting_input'].includes(run.status)) {
        await during(run); captured = true;
      }
      if (['completed', 'failed', 'stopped'].includes(run.status) || (run.status === 'waiting_input' && Date.now() - changed > 12000)) return run;
      await wait(900);
    }
    throw Error(`Task still active: ${id}`);
  }
  function record(item, runs, extra = {}) {
    item.outcome = item.outcome || resultNote(runs.at(-1));
    const manifest = { id: item.id, capturedAt: new Date().toISOString(), appUrl: app, viewport,
      source: item.group === 3 ? 'live-fixed-rule-api' : 'live-provider-api',
      runIds: runs.map(r => r.run_id), taskIds: runs.map(r => r.task_id),
      calls: runs.reduce((n, r) => n + r.budget.model_calls_used, 0),
      states: runs.map(r => ({ runId: r.run_id, status: r.status, workers: r.worker_runs.length,
        reviews: r.adaptive_reviews || [], model_called: r.office_action?.model_called,
        external_action: r.office_action?.external_action })), steps: item.steps.length, ...extra };
    fs.writeFileSync(path.join(folder, `capture-${item.id}.json`), JSON.stringify(manifest, null, 2));
    const existing = cases.findIndex(c => c.id === item.id);
    if (existing < 0) cases.push(item); else cases[existing] = item;
    fs.writeFileSync(path.join(folder, 'cases.js'), `const showcaseCases = ${JSON.stringify(cases, null, 2)};\nif (typeof module !== 'undefined') module.exports = showcaseCases; else window.showcaseCases = showcaseCases;\n`);
    save('browser-log.json', { errors, posts, cases: cases.map(c => c.id) });
    console.log(JSON.stringify({ case: item.id, ...manifest }));
  }
  try {
    await page.goto(app, { waitUntil: 'domcontentloaded' });
    for (const [id, index, title] of [
      ['rule', 3, '规则明确，系统直接整理'],
      ['missing', 4, '账面金额有依据，到账事实要补证'],
      ['handoff', 5, '人作一次选择，Agent 在原任务继续'],
    ]) {
      if (process.env.SHOWCASE_PART && process.env.SHOWCASE_PART !== 'demo1') break;
      if (process.env.SHOWCASE_CASE && process.env.SHOWCASE_CASE !== id) continue;
      const example = office[index];
      const item = { id, group: 1, short: example.title, title, instruction: example.instruction,
        boundary: '本次真实模型与原工作台实跑。只读分析，不开通账号、不修改原件。真实缺源保留，无法上传补齐的部分不伪装完成。', steps: [] };
      await page.locator('.unified-new').click();
      await page.getByRole('button', { name: 'Demo 1 · 单任务协作', exact: true }).click();
      await page.locator('.office-division-examples summary').click();
      await page.locator('.office-division-examples').getByRole('button', { name: new RegExp(example.title) }).click();
      await page.locator('.loop-contract-settings summary').click();
      await page.getByRole('spinbutton', { name: '最大轮次', exact: true }).fill('2');
      await page.getByRole('spinbutton', { name: '模型调用', exact: true }).fill('6');
      await page.getByRole('spinbutton', { name: 'Agent 执行时间', exact: true }).fill('600');
      await page.locator('.loop-contract-settings summary').click();
      await shot(item, '从一句办公要求开始', '先对齐目标、预计资料和交付内容。此时尚未调用模型。');
      const started = page.waitForResponse(r => r.request().method() === 'POST' && r.url() === `${api}/runs`);
      await page.getByRole('button', { name: '启动 Control Loop', exact: true }).click();
      const initial = (await (await started).json()).run;
      const final = await settle(initial.run_id, id, async () => {
        await view('任务');
        await shot(item, 'Agent 选择资料并处理', '这里是执行中的真实页面；处理范围由本轮计划给出，不是预设动画。');
      });
      await page.reload({ waitUntil: 'domcontentloaded' });
      await expect(page.locator('.unified-main-scroll')).toContainText(example.title);
      await expect.poll(async () => await page.getByRole('button', { name: '返回任务', exact: true }).count() + await page.getByRole('region', { name: '本次人机分工', exact: true }).count()).toBeGreaterThan(0);
      await view('任务');
      await expect(page.getByRole('region', { name: '本次人机分工', exact: true })).toBeVisible();
      await shot(item, id === 'missing' ? '保留能完成的部分' : id === 'handoff' ? '区分系统处理与人的选择' : '先看实际处理结果',
        id === 'missing' ? '账面分析与缺少到账回单分别呈现；没有回单就不声称实际收款。' : '系统已处理、需要人参与、Agent 尚未完成的工作分开显示。');
      await view('依据');
      await expect(page.getByRole('region', { name: '任务依据' })).toBeVisible();
      await shot(item, '展开原文依据', '引用对应真实表格或文档。能定位原文，不代表结论一定正确。');
      const runs = [final];
      if (id === 'handoff' && final.result?.findings.some(f => f.review?.requires_human_decision)) {
        await view('任务');
        await page.getByRole('button', { name: '查看问题与选项', exact: true }).first().click();
        const dialog = page.getByRole('dialog');
        await expect(dialog.getByRole('radio', { checked: true })).toHaveCount(0);
        await expect(dialog.getByRole('button', { name: '接受并交给 Agent', exact: true })).toBeDisabled();
        await expect(dialog.locator('.file-preview')).toBeVisible();
        await shot(item, '人先对照原文，再明确选择', '未预选答案。本次演示选择维持原规则，只请求后续只读分析。', dialog.locator('.evidence-review-decision'));
        const options = final.result.findings.find(f => f.review?.requires_human_decision).review.options;
        save('handoff-options.json', options);
        const maintain = dialog.getByRole('radio', { name: /维持|保持|遵循.*现|不开通/ }).first();
        await maintain.check();
        const continuation = page.waitForResponse(r => r.request().method() === 'POST' && r.url().endsWith('/continue'));
        await dialog.getByRole('button', { name: '接受并交给 Agent', exact: true }).click();
        const child = (await (await continuation).json()).run;
        expect(child.task_id).toBe(final.task_id);
        const childFinal = await settle(child.run_id, 'handoff-child');
        runs.push(childFinal);
        save('handoff-parent-after.json', await readRun(final.run_id));
        await page.reload({ waitUntil: 'domcontentloaded' });
        await view('任务');
        await expect(page.getByRole('navigation', { name: '切换任务分支' }).getByRole('button')).toHaveCount(2);
        await shot(item, '在同一任务里接续处理', `父任务与原成果保留，新增同任务处理分支。本次续办状态：${childFinal.status === 'completed' ? '只读分析已返回' : '仍有待处理事项'}。`);
        item.outcome = `人明确选择后，系统在同一任务内新建处理分支，不另建业务任务。${resultNote(childFinal)}`;
      } else if (id === 'handoff') {
        item.title = '变更请求的实际处理结果';
        item.outcome = `本次未形成可提交的人工选择，未伪造续办。${resultNote(final)}`;
      }
      record(item, runs);
    }
    if (!process.env.SHOWCASE_PART || process.env.SHOWCASE_PART === 'demo2') {
      await page.locator('.unified-new').click();
      await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
      await page.getByLabel('待办示例', { exact: true }).selectOption('2');
      const batch = { id: 'batch', group: 2, short: '三项办公待办一起启动', title: '多个任务，分别决定怎样执行',
        instruction: todos.join('\n\n'), boundary: '本次真实模型实跑，三次独立任务请求。每项独立预算，不是持久全局任务调度；原件只读。', steps: [] };
      await shot(batch, '准备三项真实办公待办', '办公摘要、招聘要求、往来账分别输入，没有指定 Agent 人数或分工。');
      const starts = [];
      const listener = async r => { if (r.request().method() === 'POST' && r.url() === `${api}/runs` && r.ok()) starts.push((await r.json()).run.run_id); };
      page.on('response', listener);
      await page.getByRole('button', { name: '开始全部待办', exact: true }).click();
      await expect(page.locator('.todo-receipt button')).toHaveCount(3, { timeout: 90000 });
      expect(starts).toHaveLength(3);
      save('batch-starts.json', starts);
      await shot(batch, '多个任务分别推进', '任务通过真实 API 启动；状态从服务端返回，而不是按时间播放完成动画。');
      const swarm = { id: 'swarm', group: 2, short: '复杂目标的自主分工', title: '系统自己分工，返回结果后再判断', instruction: todos[0],
        boundary: '真实模型规划、真实 Worker 回执。每批最多三个；不保证最优人数。若没有新增，明确显示不新增，不补画节点。', steps: [] };
      await page.getByRole('button', { name: '查看任务', exact: true }).first().click();
      await view('任务');
      const graph = page.getByRole('region', { name: 'Agent 分工', exact: true });
      await expect(graph).toBeVisible();
      await shot(swarm, '从目标到当前安排', '模型提出工作包，服务端检查来源、独立性与预算。画面只显示已生成的真实安排。');
      const finals = [];
      for (const [i, id] of starts.entries()) finals.push(await settle(id, `batch-task-${i + 1}`, i === 0 ? async () => {
        const planning = (await graph.innerText()).includes('正在评估执行方式');
        await shot(swarm, planning ? '系统正在评估执行方式' : '工作包执行中的实际状态', planning ? '界面还未收到分工结果，不显示虚构 Agent。后续步骤展示实际安排与回执。' : '各 Agent 只读批准资料，等待模型返回。计划节点不冒充完成回执。');
      } : undefined));
      await expect(page.locator('.workspace-current-task > b')).toHaveText(finals[0].status === 'completed' ? '可复核' : /待|暂停|未通过|停止/, { timeout: 35000 });
      await expect(graph).not.toContainText('正在检查是否需要补充工作');
      await shot(swarm, '根据结果决定是否增加工作', finals[0].adaptive_reviews?.length ? '本批返回后，协调者核对已有结果与原文；下面展示本次实际决定。' : '本次没有形成执行后调整回执，不把初始分工误称为动态扩编。');
      const firstResult = graph.getByText('查看结果', { exact: true }).first();
      if (await firstResult.count()) await firstResult.click();
      await shot(swarm, '按需查看一个 Agent 的结果', '默认只看分工和状态，点击后才展示具体结果；完整原文仍在依据页。');
      await page.getByRole('button', { name: '返回本次待办', exact: true }).click();
      await page.getByRole('button', { name: '刷新任务', exact: true }).click();
      await shot(batch, '各自完成了什么，分别交代', '简单任务与协作任务各有结果；未完成项不被其他任务的成功掩盖。');
      batch.outcome = finals.map((r, i) => `待办${i + 1}：${r.worker_runs.length ? r.worker_runs.length + '份执行 Agent 回执' : '单控制器路径'}，${r.budget.model_calls_used}次模型调用`).join('；') + '。';
      swarm.outcome = `${finals[0].worker_runs.length} 份执行 Agent 回执；${(finals[0].adaptive_reviews || []).filter(r => r.status === 'expanded').length} 次实际新增工作决定。${resultNote(finals[0])}`;
      record(batch, finals); record(swarm, [finals[0]], { sharedWith: 'batch' });
      page.off('response', listener);
    }
    for (const id of ['draft', 'send', 'judgment']) {
      if (process.env.SHOWCASE_PART && process.env.SHOWCASE_PART !== 'demo3') break;
      const old = require('../docs/showcase/office-agent-20261023/cases.js').find(c => c.id === id);
      const item = { ...old, steps: [], boundary: '本次原系统固定规则 API 实跑，不调用模型。使用测试内容和测试联系人，不发送真实邮件、不构成业务审批。' };
      await page.locator('.unified-new').click();
      await page.getByRole('button', { name: 'Demo 3 · 人机共驾', exact: true }).click();
      const section = page.getByRole('region', { name: '单步事项' });
      await section.getByLabel('事项类型').selectOption({ draft: 'extract_excerpt', send: 'send_message', judgment: 'compare_materials' }[id]);
      await section.getByLabel('事项标题').fill(old.short);
      await section.getByLabel('事项内容', { exact: true }).fill(old.content);
      if (id === 'send') await section.getByLabel('办理对象').selectOption('client-review');
      if (id === 'judgment') await section.getByLabel('第二份材料').fill(old.alternative);
      await shot(item, old.steps[0][0], old.steps[0][1]);
      const started = page.waitForResponse(r => r.request().method() === 'POST' && r.url() === `${api}/runs`);
      await section.getByRole('button', { name: '开始办理', exact: true }).click();
      const initial = (await (await started).json()).run;
      await expect(section.locator('.office-control-context')).toBeVisible();
      await shot(item, old.steps[1][0], old.steps[1][1], id === 'send' ? section.locator('.office-action-review') : undefined);
      if (id === 'draft') {
        await section.getByRole('button', { name: '编辑这份草稿' }).click();
        await section.getByLabel('编辑摘录草稿').fill('项目评审拟于周五进行。\n人工补充：交付日期尚未批准，须由项目负责人确认后再对外沟通。');
        await section.getByRole('button', { name: '保存草稿修改' }).click();
        await expect(section.locator('.office-control-context')).toContainText('第 2 版');
        await shot(item, old.steps[2][0], old.steps[2][1]);
      } else if (id === 'send') {
        for (const box of await section.getByRole('checkbox').all()) await box.check();
        await section.getByRole('button', { name: '修改内容', exact: true }).click();
        await section.getByLabel('事项内容', { exact: true }).fill('项目评审材料已整理。补充：交付日期未获批准，请勿作为正式承诺。本次仅作测试记录。');
        await section.getByRole('button', { name: '更新内容并重新核对' }).click();
        await expect(section.getByRole('button', { name: '确认登记测试发件' })).toBeDisabled();
        for (const box of await section.getByRole('checkbox').all()) await expect(box).not.toBeChecked();
        await shot(item, old.steps[2][0], old.steps[2][1], section.locator('.office-action-review'));
        for (const box of await section.getByRole('checkbox').all()) await box.check();
        await section.getByRole('button', { name: '确认登记测试发件' }).click();
        await expect(section.locator('.office-action-receipt')).toContainText('未发送真实邮件');
        await shot(item, old.steps[3][0], old.steps[3][1], section.locator('.office-action-receipt'));
      } else {
        await expect(section.getByRole('radio', { checked: true })).toHaveCount(0);
        await section.getByRole('radio', { name: '采用材料 B' }).check();
        await expect(section.getByRole('button', { name: '记录这次判断' })).toBeDisabled();
        await section.getByLabel('判断理由').fill('本次草稿暂采用较新的会议记录，正式截止日期仍请负责人确认。');
        await section.getByRole('button', { name: '记录这次判断' }).click();
        await expect(section.locator('.office-decision-result')).toContainText('不是业务审批');
        await shot(item, old.steps[2][0], old.steps[2][1], section.locator('.office-decision-result'));
      }
      const final = await readRun(initial.run_id); save(`${id}.json`, final);
      expect(final.office_action.model_called).toBe(false);
      expect(final.office_action.external_action).toBe('none');
      record(item, [final]);
    }
    expect(errors).toEqual([]);
  } finally { save('browser-log.json', { errors, posts, cases: cases.map(c => c.id) }); await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
