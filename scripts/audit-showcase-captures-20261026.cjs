const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '..');
const output = path.join(root, 'outputs/showcase-live-20261026');
const folder = path.join(root, 'docs/showcase/office-agent-20261024');
const cases = require(path.join(folder, 'cases.js'));
const runs = new Map();
function scan(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const file = path.join(dir, entry.name);
    if (entry.isDirectory()) scan(file);
    else if (entry.name.endsWith('.json')) {
      const item = JSON.parse(fs.readFileSync(file, 'utf8'));
      if (item.run_id && item.budget) {
        const previous = runs.get(item.run_id);
        if (!previous || item.version >= previous.run.version) runs.set(item.run_id, { run: item, file: path.relative(root, file) });
      }
    }
  }
}
scan(output);
const selected = new Set();
const images = [];
for (const item of cases) {
  const receipt = JSON.parse(fs.readFileSync(path.join(folder, `capture-${item.id}.json`), 'utf8'));
  assert.equal(receipt.appUrl, 'http://localhost:3000');
  assert.equal(receipt.steps, item.steps.length);
  for (const id of receipt.runIds) { assert.ok(runs.has(id), `Missing live Snapshot ${id}`); selected.add(id); }
  const calls = receipt.runIds.reduce((sum, id) => sum + runs.get(id).run.budget.model_calls_used, 0);
  assert.equal(calls, receipt.calls);
  item.steps.forEach((_, index) => {
    const file = path.join(folder, 'images', `${item.id}-${index + 1}.png`);
    images.push({ file: path.relative(root, file), sha256: crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex') });
  });
}
const rows = [...runs].map(([id, { run, file }]) => ({ id, taskId: run.task_id, selected: selected.has(id), source: file,
  mode: run.office_action ? 'fixed-rule' : 'live-model', status: run.status, calls: run.budget.model_calls_used,
  workerCount: run.worker_runs.length, adopted: run.contributions.filter(c => c.gate_status === 'adopted').length,
  findings: (run.result?.findings || run.artifact_versions.at(-1)?.findings || []).length,
  uncovered: run.plan?.uncovered_requirements?.length || 0,
  humanDecisions: run.result?.findings.filter(f => f.review?.requires_human_decision).length || 0,
  expansions: (run.adaptive_reviews || []).filter(r => r.status === 'expanded').length }));
const model = rows.filter(r => r.mode === 'live-model');
const chosen = model.filter(r => r.selected);
const summary = { capturedAt: new Date().toISOString(), cases: cases.length, screenshots: images.length,
  scope: 'capture-script runs only; excludes separate exploratory fixed-rule UI checks',
  totalModelRuns: model.length, totalModelCalls: model.reduce((n, r) => n + r.calls, 0),
  selectedModelRuns: chosen.length, selectedModelCalls: chosen.reduce((n, r) => n + r.calls, 0),
  selectedFixedRuleRuns: rows.filter(r => r.selected && r.mode === 'fixed-rule').length,
  rows, images };
fs.writeFileSync(path.join(output, 'capture-audit.json'), JSON.stringify(summary, null, 2));
fs.writeFileSync(path.join(folder, 'capture-audit.json'), JSON.stringify(summary, null, 2));
console.log(JSON.stringify({ ...summary, rows: undefined, images: undefined }, null, 2));
