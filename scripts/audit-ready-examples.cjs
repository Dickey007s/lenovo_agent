const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { checkDemoService } = require('./demo-service-preflight.cjs');
const root = path.resolve('outputs/demo-ready-20261025');
const api = process.env.DEMO_API_URL || 'http://localhost:8000';
const cases = [
  ['招聘要求', 'word-repeat/word.json', ['Python', '1', '前端', '大模型', '英文']],
  ['明确规则', 'demo1/rule.json', ['Microsoft 365', 'GitHub Enterprise', '不开通']],
  ['缺到账凭证', 'demo1/missing.json', ['1500000', '200000', '1700000']],
  ['未批准的权限变更', 'demo1/judgment.json', ['GitHub Enterprise', '不开通']],
  ['三主题办公摘要', 'final-batch/set-2-task-1.json', ['吴嘉木', 'Python', 'AI', '1500000', '1700000']],
  ['商务岗位要求', 'final-batch/set-2-task-2.json', ['大专', '优秀者可放宽', '沟通']],
  ['单笔账面摘录', 'final-batch/set-2-task-3.json', ['1500000', '200000', '1700000', '空']],
];

(async () => {
  await checkDemoService(api);
  const all = new Map();
  function scan(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const file = path.join(dir, entry.name);
      if (entry.isDirectory()) scan(file);
      else if (entry.name.endsWith('.json')) {
        const value = JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
        if (value.run_id && value.budget && value.rounds) all.set(value.run_id, value);
      }
    }
  }
  scan(root);
  const selected = [], previews = new Map();
  for (const [name, file, tokens] of cases) {
    const run = JSON.parse(fs.readFileSync(path.join(root, file), 'utf8'));
    const response = await fetch(`${api}/v1/harness/runs/${encodeURIComponent(run.run_id)}`);
    assert.equal(response.ok, true, `${name}: live run missing`);
    const live = await response.json();
    assert.equal(live.version, run.version, `${name}: saved evidence is stale`);
    assert.equal(run.status, 'completed');
    const findings = run.result?.findings ?? [];
    const narrative = findings.map(f => `${f.title}\n${f.fact_summary}\n${f.detail}`).join('\n').replace(/(?<=\d),(?=\d{3}(?:\D|$))/g, '');
    for (const token of tokens) assert(narrative.includes(token), `${name}: missing sample requirement ${token}`);
    assert(run.model_receipt?.called && run.model_receipt?.output_used, `${name}: planner was not adopted`);
    if (name === '缺到账凭证') assert(run.rounds.some(r => r.uncovered_requirements?.length || r.plan?.uncovered_requirements?.length));
    if (name === '未批准的权限变更') assert(findings.some(f => f.review?.requires_human_decision));
    const anchors = findings.flatMap(f => f.evidence_anchors || []);
    assert(anchors.length > 0);
    for (const ref of new Set(anchors.map(a => a.file_ref))) {
      if (previews.has(ref)) continue;
      const result = await fetch(`${api}/v1/harness/workspace/files/${encodeURIComponent(ref)}`);
      assert(result.ok, `${name}: source unavailable`);
      const preview = await result.json();
      assert(preview.security.integrity_verified && preview.security.read_only);
      previews.set(ref, preview);
    }
    selected.push({ name, run_id: run.run_id, task_id: run.task_id, instruction: run.instruction,
      status: run.status, model_calls: run.budget.model_calls_used,
      findings: findings.map(f => ({ title: f.title, fact: f.fact_summary, detail: f.detail })),
      anchor_count: anchors.length, workers: run.worker_runs.filter(w => w.model_called).length,
      adopted_workers: run.worker_runs.filter(w => w.output_used).length,
      adjustments: run.adaptive_reviews.map(r => r.status), snapshot: file });
  }
  const summary = { api, web: 'http://localhost:3000', generated_at: new Date().toISOString(),
    total_runs: all.size, total_model_calls: [...all.values()].reduce((sum, r) => sum + r.budget.model_calls_used, 0),
    selected_model_calls: selected.reduce((sum, r) => sum + r.model_calls, 0), selected,
    source_count: previews.size, checks: 'Fixed sample fields, live version and safe-source availability; not a general semantic verifier.',
    excluded: ['batch: broad summaries contain unsupported interpretation', 'demo1/word: omitted requested bonus conditions', 'repeat/task1: bonus conditions absent from adopted findings'],
  };
  fs.writeFileSync(path.join(root, 'validated-examples.json'), JSON.stringify(summary, null, 2));
  fs.writeFileSync(path.join(root, 'source-previews.json'), JSON.stringify([...previews.values()], null, 2));
  console.log(JSON.stringify({ total_runs: summary.total_runs, calls: summary.total_model_calls, selected: selected.length, selected_calls: summary.selected_model_calls, sources: previews.size }));
})().catch(error => { console.error(error); process.exitCode = 1; });
