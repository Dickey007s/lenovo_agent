// One explicitly authorized real task. No mocked responses or automatic recovery.
const { chromium, expect } = require('../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

async function main() {
  const output = path.resolve(process.argv[2] || 'docs/reports/demo1-real-task-20261010');
  fs.mkdirSync(path.join(output, 'stills'), { recursive: true });
  fs.mkdirSync(path.join(output, 'raw'), { recursive: true });
  const save = (name, data) => fs.writeFileSync(path.join(output, name), JSON.stringify(data, null, 2));
  const browser = await chromium.launch({ channel: 'msedge', headless: false });
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, locale: 'zh-CN',
    recordVideo: { dir: path.join(output, 'raw'), size: { width: 1920, height: 1080 } } });
  const page = await context.newPage();
  const errors = [], steps = [], mutations = [];
  let snapshot = null;
  const started = Date.now();
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/v1/**', async route => {
    const request = route.request();
    if (!['GET', 'HEAD', 'OPTIONS'].includes(request.method())) {
      const body = request.postDataJSON();
      if (mutations.length || !request.url().endsWith('/harness/runs') || body.action
        || body.loop?.max_model_calls !== 6 || body.loop?.max_rounds !== 3) {
        errors.push('Unexpected mutation blocked');
        return route.abort('blockedbyclient');
      }
      mutations.push({ url: request.url(), body });
      save('request.json', mutations);
    }
    return route.continue();
  });
  async function mark(title) {
    const still = `stills/${String(steps.length + 1).padStart(2, '0')}.png`;
    steps.push({ title, time: (Date.now() - started) / 1000, still });
    await page.screenshot({ path: path.join(output, still) });
    save('steps.json', steps);
    await page.waitForTimeout(2500);
  }
  try {
    await page.goto('http://localhost:3000/');
    await page.getByRole('textbox', { name: '任务指令' }).fill('核对产品管理目录的PRD、上线配置及两份测试报告，判断能否上线。生成上线合规与风险报告和逐功能风险台账，列明未满足条件及整改建议；不执行上线或修改配置。');
    await page.getByRole('radio', { name: '允许生成文件' }).check();
    await page.locator('.loop-contract-settings > summary').click();
    await page.getByRole('spinbutton', { name: '最大轮次' }).fill('3');
    await page.getByRole('spinbutton', { name: '模型调用' }).fill('6');
    await page.getByRole('spinbutton', { name: 'Agent 执行时间' }).fill('600');
    await page.locator('.loop-contract-settings > summary').click();
    await mark('输入：核对上线资料，交付报告和逐功能台账');
    const responsePromise = page.waitForResponse(r => r.url().endsWith('/harness/runs') && r.request().method() === 'POST', { timeout: 45000 });
    await page.getByRole('button', { name: '启动 Control Loop' }).click();
    const response = await responsePromise;
    if (!response.ok()) throw new Error(`Start failed: ${response.status()}`);
    snapshot = (await response.json()).run;
    save('snapshot.json', snapshot);
    await expect(page.locator('.workspace-current-task')).toBeVisible();
    await mark('处理：服务端已接收任务，开始本次执行');
    const deadline = Date.now() + 750000;
    let lastStatus = '';
    while (Date.now() < deadline) {
      const response = await context.request.get(`http://localhost:8010/v1/harness/runs/${snapshot.run_id}`);
      if (!response.ok()) throw new Error(`Snapshot failed: ${response.status()}`);
      snapshot = await response.json();
      save('snapshot.json', snapshot);
      if (snapshot.status !== lastStatus) {
        console.log(JSON.stringify({ status: snapshot.status, calls: snapshot.budget.model_calls_used, files: snapshot.workspace_artifacts.length }));
        lastStatus = snapshot.status;
      }
      if (['completed', 'failed', 'stopped', 'waiting_input', 'paused'].includes(snapshot.status)) break;
      await page.waitForTimeout(1500);
    }
    if (!['completed', 'failed', 'stopped', 'waiting_input', 'paused'].includes(snapshot.status)) throw new Error('Observation deadline reached; saved Run may still be active');
    await page.waitForTimeout(1200);
    await mark('当前结果：文件检查、业务结论与待办分别保留');
    await page.getByRole('button', { name: /成果与建议/ }).click();
    await mark('交付：查看本次生成的报告与台账');
    const downloads = [];
    for (const artifact of snapshot.workspace_artifacts) {
      if (artifact.verifier_status !== 'passed') continue;
      const response = await context.request.get(new URL(artifact.download_path, 'http://localhost:8010').href);
      if (!response.ok()) throw new Error(`Download failed: ${response.status()}`);
      const bytes = await response.body();
      const name = path.basename(artifact.file_name);
      fs.writeFileSync(path.join(output, name), bytes);
      downloads.push({ name, bytes: bytes.length });
    }
    await page.setViewportSize({ width: 390, height: 844 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    await page.screenshot({ path: path.join(output, 'stills/mobile.png') });
    save('receipt.json', { runId: snapshot.run_id, status: snapshot.status, budget: snapshot.budget,
      downloads, steps, pageErrors: errors, mobileOverflow: overflow, mutationCount: mutations.length,
      provenance: 'Real local API and configured provider; unedited headed Edge recording; no mocks',
      limitation: 'Single task observation, not a general long-task or business-approval proof' });
    expect(errors).toEqual([]);
    expect(overflow).toBeLessThanOrEqual(0);
  } finally {
    const video = page.video();
    await context.close();
    await video.saveAs(path.join(output, 'task.webm'));
    await video.delete();
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
