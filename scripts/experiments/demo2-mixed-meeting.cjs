// Inspect one real meeting from intake to per-task receipts without forcing a topology.
const { chromium, expect } = require('../../apps/web/node_modules/@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const handoff = process.argv.includes('--handoff');
const layout = process.argv.find(arg => arg.startsWith('--layout='))?.slice(9);
function deliveryManifest(layout) {
  const spec = require('./demo2_delivery_groups.json');
  if (!['grouped', 'separate'].includes(layout)) throw Error('unknown delivery layout');
  return { minutes: ['周会交接记录', ...spec.clauses.map(c => c.text), spec[layout].closing].join('\n'),
    expected: spec[layout].groups.map(ids => ({label: ids.map(i => spec.clauses[i].label).join('、'),
      files: ids.flatMap(i => spec.clauses[i].files), scope: ids.flatMap(i => spec.clauses[i].scope)})) };
}
const manifest = layout ? deliveryManifest(layout) : handoff ? require('./demo2_handoff_meeting.json') : require('./demo2_mixed_meeting.json');
const web = process.env.DEMO_WEB_URL || 'http://localhost:3046';
const api = process.env.DEMO_API_URL || 'http://localhost:8046';
const stamp = new Date().toISOString().replace(/[:.]/g, '');
const root = path.resolve('outputs/research/' + (layout ? 'demo2-delivery-' + layout + '-' : handoff ? 'demo2-handoff-meeting-' : 'demo2-mixed-meeting-') + stamp);
const owner = 'qa-mixed-' + stamp;
const digest = x => createHash('sha256').update(x).digest('hex');
const save = (file, x) => fs.writeFileSync(path.join(root, file), JSON.stringify(x, null, 2), { flag: 'wx' });
const recording = process.argv.includes('--record');

function observationSettled(run) {
  return ['completed', 'failed', 'stopped'].includes(run.status) ||
    (run.status === 'waiting_input' && (run.scopeBlocked === true || (Boolean(run.recovery) && run.next !== 'dispatch_workers')));
}

async function main() {
  fs.mkdirSync(root);
  save('freeze.json', { manifest, runner: digest(fs.readFileSync(__filename)), web, api });
  const report = { items: [], runs: [], errors: [] }, starts = [], posts = [];
  let browser, context, video;
  try {
    const catalog = await fetch(api + '/v1/harness/workspace').then(r => r.json());
    const refs = new Map(catalog.folders.flatMap(f => f.files.map(i => [i.display_label, i.file_ref])));
    if (!manifest.expected.every(e => e.files.every(f => refs.has(f)))) throw Error('public sources unavailable');
    browser = await chromium.launch({ channel: 'msedge' });
    const viewport = recording ? { width: 1280, height: 880 } : { width: 1440, height: 1080 };
    context = await browser.newContext({ viewport, ...(recording ? { recordVideo: { dir: root, size: viewport } } : {}) });
    const page = await context.newPage();
    video = page.video();
    const t0 = performance.now();
    const mark = name => { if (recording) (report.marks ??= {})[name] = (performance.now() - t0) / 1000; };
    const hold = ms => recording ? page.waitForTimeout(ms) : Promise.resolve();
    await page.route(api + '/v1/harness/**', route => route.continue({
      headers: { ...route.request().headers(), 'x-user-id': owner },
    }));
    const runURL = api + '/v1/harness/runs';
    page.on('request', r => { if (r.method() === 'POST' && r.url().startsWith(api)) posts.push(new URL(r.url()).pathname); });
    page.on('response', r => {
      if (r.request().method() === 'POST' && r.url() === runURL) starts.push((async () => {
        const input = r.request().postDataJSON(), run = (await r.json()).run;
        return { id: run.run_id, task: run.task_id, input: digest(input.instruction), http: r.status(),
          readonly: input.execution_policy === 'automatic_readonly' && input.output_preference === 'analysis_only' && !input.action,
          simulated: !!input.simulated };
      })());
    });
    await page.goto(web);
    await page.getByRole('button', { name: 'Demo 2 · 自适应执行', exact: true }).click();
    const group = page.getByRole('region', { name: '多任务待办', exact: true });
    await group.getByText('从会议纪要拆分待办').click();
    await group.getByLabel('会议纪要').fill(manifest.minutes);
    if (recording) await group.getByLabel('会议纪要').evaluate(el => { el.scrollTop = 0; el.scrollIntoView({ block: 'center' }); });
    mark('minutes');
    await hold(4500);
    const [splitResponse] = await Promise.all([page.waitForResponse(r => r.url() === api + '/v1/harness/minutes/split', { timeout: 95000 }),
      group.getByRole('button', { name: '拆分待办', exact: true }).click()]);
    const split = await splitResponse.json();
    report.split = { http: splitResponse.status(), method: split.method, todos: split.todos, humanNotes: split.human_followups, beforeConfirm: posts.filter(p => p.endsWith('/runs')).length };
    if (layout) await group.screenshot({ path: path.join(root, 'intake.png') });
    if (report.split.beforeConfirm || split.todos?.length !== manifest.expected.length) throw Error('candidate count or premature execution');
    for (const [i, todo] of split.todos.entries()) {
      const input = await group.locator('#todo-' + i).inputValue();
      const matches = manifest.expected.filter(e => e.files.every(f => input.includes(f)) && e.scope.every(s => input.includes(s)) &&
        (!layout || !manifest.expected.some(other => other !== e && other.files.some(f => input.includes(f)))));
      const quote = todo.source_quote?.trim();
      if (matches.length !== 1 || !quote || !(layout ? manifest.minutes.includes(quote) && input === todo.instruction :
        manifest.minutes.split('\n').some(l => l.includes(matches[0].label) && l.includes(quote))) ||
        !(await group.getByRole('checkbox', { name: '纳入待办 ' + (i + 1), exact: true }).isChecked())) throw Error('candidate scope/quote mismatch');
      report.items.push({ label: matches[0].label, input: digest(input), refs: matches[0].files.map(f => refs.get(f)) });
    }
    if (new Set(report.items.map(x => x.label)).size !== manifest.expected.length) throw Error('duplicate target');
    if (recording) {
      await group.getByText('拆分时的纪要原句', { exact: true }).first().click();
      await group.locator('.todo-seed-note').evaluate(el => el.scrollIntoView({ block: 'start' }));
      mark('candidates');
      await hold(5200);
    }
    mark('confirm');
    await group.getByRole('button', { name: '开始全部待办', exact: true }).click();
    await expect(group.getByRole('button', { name: '查看任务', exact: true })).toHaveCount(manifest.expected.length, { timeout: 90000 });
    const accepted = report.accepted = await Promise.all(starts);
    if (accepted.length !== manifest.expected.length || new Set(accepted.map(x => x.task)).size !== manifest.expected.length ||
      !accepted.every(x => x.http === 202 && x.readonly && !x.simulated)) throw Error('unexpected start contract');
    if (recording) await group.locator('h1').evaluate(el => el.scrollIntoView({ block: 'start' }));
    mark('accepted');
    const deadline = Date.now() + 660000;
    do {
      report.runs = await Promise.all(accepted.map(async a => {
        const item = report.items.find(i => i.input === a.input);
        if (!item) throw Error('started input not confirmed');
        const response = await fetch(runURL + '/' + a.id, { headers: { 'x-user-id': owner }, signal: AbortSignal.timeout(15000) });
        if (!response.ok) throw Error('snapshot HTTP ' + response.status);
        const r = await response.json(), findings = r.result?.findings || [];
        const anchored = new Set(findings.flatMap(f => (f.evidence_anchors || []).map(e => e.file_ref)));
        return { label: item.label, id: a.id, status: r.status, phase: r.phase, version: r.version, mode: r.topology_admission?.mode,
          scopeBlocked:r.status === 'waiting_input' && r.events?.at(-1)?.event_name === 'automatic_scope_blocked',
          ...(handoff ? {simulated:r.simulated, called:r.model_receipt?.called, used:r.model_receipt?.output_used,
            analysisReceipt:r.analysis_receipt && {called:r.analysis_receipt.called, used:r.analysis_receipt.output_used},
            gateNodes:(r.workflow?.nodes || []).filter(n => ['human_gate','delivery'].includes(n.kind) || n.node_id === 'deliver')
              .map(n => ({kind:n.kind,refKind:n.ref_kind,label:n.label,state:n.status})),
            reviewRequired:findings.map(f => !!f.review?.requires_human_decision)} : {}),
          reasons: r.topology_admission?.reasons, actualAgents: r.workflow?.state.agent_count, delegated: r.workflow?.state.delegated_count,
          calls: r.budget?.model_calls_used, workers: (r.worker_runs || []).map(w => ({ called: w.model_called, used: w.output_used })),
          review: (r.adaptive_reviews || []).map(v => ({ origin: v.origin, added: v.added_branch_ids.length })),
          next: r.rounds?.at(-1)?.next_step?.decision, recovery: r.rounds?.at(-1)?.next_step?.recovery_kind,
          needed: item.refs, anchored: [...anchored], allExpectedAnchored: item.refs.every(s => anchored.has(s)),
          findings: findings.map(f => ({ title: f.title, fact: f.fact_summary, anchors: (f.evidence_anchors || []).map(e => ({ ref: e.file_ref, start: e.start, end: e.end })) })) };
      }));
      if (report.runs.every(observationSettled)) break;
      if (Date.now() > deadline) throw Error('observation deadline; no terminal claim');
      await page.waitForTimeout(1700);
    } while (true);
    const rows = group.locator(':scope > ol > li');
    for (const [i, item] of report.items.entries()) {
      const r = report.runs.find(x => x.label === item.label);
      if (r.actualAgents != null) await expect(rows.nth(i).locator('.todo-agents')).toHaveText('×' + r.actualAgents, { timeout: 30000 });
      if (r.delegated > 0) await expect(rows.nth(i).locator('.todo-receipt')).toContainText('已委派 ' + r.delegated + ' 个子 Agent');
      r.ui = await rows.nth(i).locator('.todo-receipt').innerText();
    }
    await group.screenshot({ path: path.join(root, 'actual-batch.png') });
    if (recording) {
      await group.locator('h1').evaluate(el => el.scrollIntoView({ block: 'start' }));
      mark('settled');
      await hold(4600);
      const reference = rows.nth(report.items.findIndex(i => i.refs.length === 2));
      await reference.getByText('分工依据', { exact: true }).click();
      await reference.locator('.todo-row-head').evaluate(el => el.scrollIntoView({ block: 'start' }));
      mark('reason');
      await hold(6500);
      mark('end');
    }
  } catch (e) {
    report.errors.push(e.message.slice(0, 700)); process.exitCode = 1;
  } finally {
    report.posts = posts;
    save('report.json', report);
    if (context) await context.close();
    if (video) await video.saveAs(path.join(root, 'session.webm'));
    if (browser) await browser.close();
    console.log(root, report.errors, report.runs.map(r => [r.label, r.status, r.mode, r.actualAgents, r.allExpectedAnchored]));
  }
}
module.exports = {observationSettled};
if (require.main === module) main().catch(e => { console.error(e.message); process.exitCode = 1; });
