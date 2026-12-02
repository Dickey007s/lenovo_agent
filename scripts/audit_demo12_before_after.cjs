const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const report = path.join(root, 'docs/reports/september-progress-20261010');
const read = p => JSON.parse(fs.readFileSync(path.join(root, 'docs/reports', p), 'utf8'));
const oldOutput = 'demo12-reliability-20260920/live/single_readonly-181737/';
const newOutput = 'demo12-handoff-20260921/live/single_readonly-194929/';
const oldCounts = 'demo12-outcomes-20260922/live/swarm_readonly-154403/';
const newCounts = 'demo12-source-checks-20260922/live/swarm_readonly-171327/';
const a = read(oldOutput + 'receipt.json'), b = read(newOutput + 'receipt.json');
assert.equal(read(oldOutput + 'start-request.json').instruction, read(newOutput + 'start-request.json').instruction);
assert.equal(a.files.length, 2); assert.equal(b.files.length, 0);
assert.equal(a.topology.mode, b.topology.mode);
assert.equal(a.budget.model_calls_used, 3); assert.equal(b.budget.model_calls_used, 3);
const outputSuppressed = read(newOutput + 'snapshot.json').events.some(e => e.event_name === 'office_output_suppressed');
assert.ok(outputSuppressed);
const before = read(oldCounts + 'snapshot.json'), after = read(newCounts + 'snapshot.json');
const coverage = (s, ref) => s.rounds.flatMap(r => r.model_input_coverage || []).find(c => c.file_ref === ref);
const uxRef = 'forte-3913d2ccb62b9b02';
assert.equal(coverage(before, uxRef).provided_count, 60);
assert.equal(coverage(after, uxRef).provided_count, 212);
assert.equal(coverage(after, uxRef).total_count, 212);
const currentFinding = after.artifact_versions.at(-1).findings.find(f => f.fact_summary?.includes('7个P0'));
assert.ok(currentFinding);
const continuation = read('demo12-reliability-20260920/live/swarm-180020/continuation-checks.json');
assert.ok(Object.values(continuation).every(v => v === true));
const swarm = read('demo12-handoff-20260921/live/swarm_handoff-194754/snapshot.json');
assert.equal(swarm.worker_runs.length, 5);
assert.equal(swarm.contributions.filter(c => c.gate_status === 'adopted').length, 4);
assert.deepEqual(swarm.contributions.filter(c => c.input_contribution_ids?.length).map(c => c.input_contribution_ids.length).sort(), [1, 2]);
const result = {
  checked_on: '2026-10-10', scope: 'Read-only audit of saved September runs, not fresh provider execution',
  output: {same_instruction: true, old_source: oldOutput, new_source: newOutput, before_files: 2, after_files: 0, output_suppressed:outputSuppressed, route: a.topology.mode, calls_each: 3, both_status: [a.status,b.status]},
  counts: {old_source: oldCounts, new_source: newCounts, current_saved_finding: {title:currentFinding.title,fact:currentFinding.fact_summary}, limitation:'The new live finding does not restate the total 13; that rejection is verified by saved-response replay tests.'},
  coverage: {old_source:oldCounts,new_source:newCounts,file:'用户交互行为日志.xlsx',before_rows:60,after_rows:212,total_rows:212,scope:'Input supply only, not full understanding'},
  continuation: {source:'demo12-reliability-20260920/live/swarm-180020/continuation-checks.json',...continuation,limit:'Framework existed before September; real child still waiting_input'},
  handoff: {source:'demo12-handoff-20260921/live/swarm_handoff-194754/snapshot.json',workers:5,adopted:4,waiting:1,downstream_parent_counts:[1,2],limit:'Different task from September 20; no speed or quality A/B claim; predates reviewed_handoffs_v1'},
};
fs.mkdirSync(path.join(report, 'evidence'), {recursive:true});
fs.writeFileSync(path.join(report, 'evidence/before-after-audit.json'), JSON.stringify(result,null,2));
console.log(JSON.stringify(result,null,2));
