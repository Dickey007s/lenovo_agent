// Reinspect the same two accepted runs, without a model call or a control POST.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const base = 'http://localhost:8046/v1/harness';
async function audit(dir) {
  const freeze = JSON.parse(fs.readFileSync(path.join(dir, 'freeze.json'), 'utf8'));
  assert.deepEqual(freeze.manifest, require('./demo2_handoff_meeting.json'));
  assert.equal(freeze.api + '/v1/harness', base);
  const id = /^demo2-handoff-meeting-(\d{4}-\d{2}-\d{2}T\d{9}Z)$/.exec(path.basename(dir))?.[1];
  assert.ok(id);
  async function get(endpoint) {
    const r = await fetch(base + endpoint, {headers:{'x-user-id':'qa-mixed-' + id}, signal:AbortSignal.timeout(15000)});
    assert.ok(r.ok, String(r.status));
    return r.json();
  }
  const list = (await get('/runs?limit=20')).runs;
  assert.equal(list.length, 2);
  assert.equal(new Set(list.map(r => r.task_id)).size, 2);
  const rows = [];
  for (const l of list) {
    const r = await get('/runs/' + l.run_id);
    const item = freeze.manifest.expected.filter(e => e.files.every(f => r.instruction.includes(f)) && e.scope.every(s => r.instruction.includes(s)));
    assert.equal(item.length, 1, 'cannot associate a run with a unique frozen requirement');
    const slot = item[0].label;
    assert.ok(!r.simulated && r.execution_policy === 'automatic_readonly');
    const findings = [];
    for (const f of r.result?.findings || []) {
      const anchors = [];
      for (const a of f.evidence_anchors || []) {
        const preview = await get('/workspace/files/' + a.file_ref);
        const line = a.locator_kind === 'text_lines' ? preview.text?.split(/\r?\n/).slice(a.start-1, a.end).join('\n') : undefined;
        anchors.push({file:preview.display_label, kind:a.locator_kind, start:a.start, end:a.end,
          excerpt:a.excerpt, matchesPreview: typeof line === 'string' && line.includes(a.excerpt)});
      }
      findings.push({title:f.title, fact:f.fact_summary, anchors});
    }
    rows.push({slot, task:r.task_id, run:r.run_id, version:r.version, status:r.status,
      eventNames:r.events.map(e => e.event_name), planner:r.model_receipt, analysis:r.analysis_receipt,
      workerReceipts:r.worker_runs.map(w => ({called:w.model_called, used:w.output_used, outcome:w.outcome})),
      calls:r.budget.model_calls_used, topology:r.topology_admission?.mode, agents:r.workflow.state.agent_count,
      delegated:r.workflow.state.delegated_count, effectReceipts:r.effect_receipts.length,
      units:r.plan?.units.map(u => ({humanGate:u.requires_human_gate, sideEffect:u.side_effect})),
      workflow:r.workflow.nodes.map(n => ({kind:n.kind, refKind:n.ref_kind, status:n.status, statusLabel:n.status_label})),
      decisionRequests:r.decision_requests.length, decisions:r.decision_records.length, findings});
  }
  assert.equal(new Set(rows.map(r => r.slot)).size, 2);
  fs.writeFileSync(path.join(dir, 'readonly-audit.json'), JSON.stringify({method:'GET only',rows}, null, 2), {flag:'wx'});
}
audit(process.argv[2]).catch(e => {console.error(e.message); process.exitCode = 1});
