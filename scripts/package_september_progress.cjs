const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const out = path.join(root, 'docs/reports/september-progress-20261010');
const files = {
  'evidence/before-after-validation.txt': 'docs/reports/september-progress-20261010/BEFORE-AFTER.md',
  'evidence/count-error-audit.txt': 'docs/reports/demo12-outcomes-20260922/swarm-content-audit.md',
  'assets/calm.png': 'outputs/demo1-calm-20261010/live-1920.png',
  'evidence/calm-ui.txt': 'docs/evidence/DR-0076-CALM-EVIDENCE-20261010.md',
  'evidence/evidence-anchor-contract.txt': 'docs/decisions/DR-0029-server-verified-evidence-anchors.md',
  'evidence/layout-matching.txt': 'docs/decisions/DR-0036-outcome-first-and-layout-tolerant-evidence.md',
  'evidence/handoff-contract.txt': 'docs/decisions/DR-0065-output-policy-and-scoped-dependency-handoffs.md',
  'evidence/reviewed-handoff-contract.txt': 'docs/decisions/DR-0066-reviewed-handoffs-and-output-agreement.md',
  'assets/current.png': 'docs/reports/demo1-real-task-20261010/stills/current.png',
  'assets/delivery.png': 'docs/reports/demo1-real-task-20261010/stills/downloads.png',
  'assets/before.png': 'docs/reports/demo12-simple-20260922/screenshots/before-progress.png',
  'assets/after.png': 'docs/reports/demo12-simple-20260922/screenshots/after-progress.png',
  'assets/handoff.png': 'docs/reports/demo12-handoff-20260921/fixtures/handoff-1440.png',
  'assets/loop.png': 'docs/reports/system-flow-20261010/02-control-loop@2x.png',
  'assets/swarm.png': 'docs/reports/system-flow-20261010/03-swarm@2x.png',
  'assets/case.png': 'docs/reports/system-flow-20261010/04-real-task@2x.png',
  'assets/task.webm': 'docs/reports/demo1-real-task-20261010/task.webm',
  'assets/review.webm': 'docs/reports/demo1-real-task-20261010/review.webm',
  'downloads/release-report.docx': 'docs/reports/demo1-real-task-20261010/上线合规与风险报告.docx',
  'downloads/release-ledger.csv': 'docs/reports/demo1-real-task-20261010/上线功能风险逐项台账.csv',
  'downloads/finance-unpaid.csv': 'docs/reports/demo12-outcomes-20260922/live/finance-154212/未付统计.csv',
  'downloads/finance-unreceived.csv': 'docs/reports/demo12-outcomes-20260922/live/finance-154212/未收统计.csv',
  'downloads/finance-note.md': 'docs/reports/demo12-outcomes-20260922/live/finance-154212/跨期核对说明.md',
  'evidence/requirements.txt': 'docs/evidence/DR-0059-EXPLICIT-REQUIREMENT-AND-ANALYSIS-RECOVERY-EVIDENCE-20260902.md',
  'evidence/new-task.txt': 'docs/evidence/DR-0060-NEW-TASK-CONVERSATION-EVIDENCE-20260903.md',
  'evidence/redesign.txt': 'docs/evidence/DR-0061-REFERENCE-ALIGNED-CAPABILITIES-EVIDENCE-20260911.md',
  'evidence/reliability.txt': 'docs/reports/demo12-reliability-20260920/README.md',
  'evidence/handoff.txt': 'docs/reports/demo12-handoff-20260921/README.md',
  'evidence/research.txt': 'docs/research/HUMAN-AGENT-TOP-VENUE-TO-DEMO12-20260922.md',
  'evidence/research-implementation.txt': 'docs/reports/demo12-research-20260922/README.md',
  'evidence/simple.txt': 'docs/reports/demo12-simple-20260922/README.md',
  'evidence/outcomes.txt': 'docs/reports/demo12-outcomes-20260922/README.md',
  'evidence/source-checks.txt': 'docs/reports/demo12-source-checks-20260922/README.md',
  'evidence/integration.txt': 'docs/evidence/DR-0072-INTEGRATION-20261007.md',
  'evidence/disclosure.txt': 'docs/evidence/DR-0073-FOCUSED-WORKSPACE-20261008.md',
  'evidence/execution-detail.txt': 'docs/evidence/DR-0074-EXECUTION-DETAIL-20261008.md',
  'evidence/demo1.txt': 'docs/evidence/DR-0075-DEMO1-CLARITY-20261010.md',
  'evidence/release-receipt.json': 'docs/reports/demo1-real-task-20261010/receipt.json',
  'evidence/finance-audit.json': 'docs/reports/demo12-outcomes-20260922/live/finance-154212/independent-audit.json',
};
for (const [target, source] of Object.entries(files)) {
  const dest = path.join(out, target);
  fs.mkdirSync(path.dirname(dest), {recursive: true});
  fs.copyFileSync(path.join(root, source), dest);
}
fs.writeFileSync(path.join(out, 'asset-sources.json'), JSON.stringify(files, null, 2));
const snapshotPath = 'docs/reports/demo12-handoff-20260921/live/swarm_handoff-194754/snapshot.json';
const snapshot = JSON.parse(fs.readFileSync(path.join(root, snapshotPath), 'utf8'));
const example = snapshot.artifact_versions.at(-1).findings.find(f => f.title === 'P0 功能提测率须达 100% 方可上线');
if (!example || example.evidence_anchors[0].start !== 89) throw new Error('Evidence example no longer matches its source');
fs.writeFileSync(path.join(out, 'evidence/captured-example.json'), JSON.stringify({source:snapshotPath,date:'2026-09-21',title:example.title,fact:example.fact_summary,anchors:example.evidence_anchors.map(({role,label,locator_kind,start,end,excerpt})=>({role,label,locator_kind,start,end,excerpt})),limit:'Location evidence, not semantic correctness'},null,2));
fs.writeFileSync(path.join(out, 'evidence/two-waves.json'), JSON.stringify({source:snapshotPath,date:'2026-09-21',status:snapshot.status,model_calls:snapshot.budget.model_calls_used,worker_count:snapshot.worker_runs.length,branches:snapshot.branches.map(b=>({title:b.title,state:b.status,parents:b.depends_on.map(id=>snapshot.branches.find(p=>p.branch_id===id)?.title),contributions:snapshot.contributions.filter(c=>c.branch_id===b.branch_id).map(c=>({state:c.gate_status,parent_count:c.input_contribution_ids?.length??0}))})),limit:'This run predates the reviewed_handoffs_v1 protocol'},null,2));
console.log(`Copied ${Object.keys(files).length} verified local assets; no model calls.`);
