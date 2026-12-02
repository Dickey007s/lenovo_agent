# Office Agent V0.2 architecture

Explicit listed meeting actions go through a deterministic text intake before the existing split paths. Only selected instructions enter the existing read-only Run path. Import provenance is client-local and is not a Run evidence anchor. [DR-0127](decisions/DR-0127-import-listed-meeting-actions.md).

The provider HTTP client policy can be selected explicitly per API process with `LLM_TRUST_ENV`. It defaults to honoring HTTPX environment configuration; it does not change TLS verification, authorization, evidence checks or retry budgets. [DR-0126](decisions/DR-0126-opt-in-model-transport-policy.md).

For the exact two-workbook feature extraction contract, Analyst receives server-bound rows and requested columns. The candidate's file, unit and value must match; published text and evidence labels are rebuilt from the approved cells. [DR-0124](decisions/DR-0124-bind-feature-extract-to-source-cells.md).

The intake parser links an explicitly owned tracking row to at most one complete matching decision entry before nomination. It does not cluster by owner or decide worker topology. [DR-0123](decisions/DR-0123-bind-repeated-handoff-to-tracking-row.md).

For supported structured minutes, the model nominates source rows. The server owns their topic, source text and conditional timing. Future checks are not Task inputs or scheduled work. [DR-0122](decisions/DR-0122-topic-and-trigger-bound-intake.md).

[交付单位绑定](decisions/DR-0116-bind-delivery-units-before-dispatch.md)在只读候选层完成，先于用户确认与 Topology Admission。交付物包含三个事实不等于计划有三个独立分支。

## DR-0098 Prepared Action Inputs

Twelve synthetic example inputs use the original OfficeActionWorkbench form and fixed server policy. The browser catalog carries presenter/test metadata separately from ActionInput; only input is submitted. No new runtime, policy, permission, model or workspace import. See [DR-0098](decisions/DR-0098-demo3-ready-boundary-examples.md).

## DR-0097 Primary-first Planning

Business units and execution strategy are separate. Built-in Planner proposes primary/delegate; automatic admission retains the final safety/budget decision. Multiple units can use one ordinary Analyst invocation without dropping Branch accounting. A three-entry trusted method catalog exposes metadata to planning and selected bodies only to analysis. No new framework or runtime. Single-unit/team post-result reviews remain; multi-unit primary expansion is still missing. See [DR-0097](decisions/DR-0097-primary-agent-and-bounded-skills.md).

## DR-0096 Single-to-Delegated Execution

Eligible automatic readonly single-unit plans use the existing Worker/Contribution ledger, keeping single_controller until validated additions commit. Existing reviewer/executor is reused, with no second scheduler or dependency. Review origin distinguishes single_agent/worker_wave. Branch-scoped finding IDs preserve same-title parent findings. Manual, deferred/uncovered, multi-unit conservative and unsafe routes remain unchanged. Supersedes DR-0091's single-controller exclusion only for this slice. See [DR-0096](decisions/DR-0096-single-agent-result-driven-delegation.md).

## DR-0093 Focused Business Projection

Follow-up private round questions remain model context; public round questions use the Snapshot instruction for same-task follow-up runs. Steering remains separate. No new route, execution authority or budget policy. The browser shares actual WorkUnit/Contribution lanes between task and collaboration views. See [decision](decisions/DR-0093-blurt-focused-workbench.md) and [evidence](evidence/DR-0093-BLURT-WORKBENCH-20261025.md).

## DR-0091 Bounded Post-wave Adaptation

In automatic_readonly collaboration, returned adopted contributions can trigger up to two budget-reserved coordinator calls. The coordinator sees bounded safe source content and actual findings, not privileged catalog fields. Validated additions extend the existing plan/Branch/WorkUnit graph atomically with the wave commit; no existing result is overwritten. Additions use the normal Worker, contribution, source and handoff gates. Max3 workers per ready wave; max2 additions per review; max12 plan units. Manual admission is unchanged. Pause/stop races discard additions; interrupted reviewing records become discarded and are not replayed. Single-controller routes do not yet expand this way. See [DR-0091](decisions/DR-0091-result-driven-bounded-adaptation.md) and its Evidence for the real-provider no-add boundary.

## DR-0090 Dependency Stages

The browser groups actual WorkUnits by dependency depth, resolving work_unit_id/unit_id/branch_id references; unknown parents and cycles stay unknown. Stages are not dispatch waves. Existing Contribution/attempt joins supply current results; more than three nodes use folded excerpts. The new five-step brief exercises existing DR-0066 handoffs and DR-0086 automatic_readonly, without Runtime or admission changes. See [DR-0090](decisions/DR-0090-multistage-worker-display.md).


## DR-0089 Todo Outcome Projection

Todo summaries reuse the responsibility projection; admission and execution receipts are separate fields in each row. Pre-reserved work is not counted as running; a primary Worker receipt is not a second Agent. Work-package output joins the latest Contribution by ID, Branch and current attempt. The browser keeps its batch composer mounted across detail/space navigation, not across refresh. No Runtime, admission policy, store or permission change. See DR-0089 and [DR-0125](decisions/DR-0125-separate-todo-route-and-execution-receipt.md).

## DR-0088 Evidence-Based Responsibility Projection

`task-responsibility.ts` projects existing public findings, Branch completion, anchors, decisions, missing requirements and recovery facts. It does not add a confidence estimator, permission Gate or scheduler. Context-only citations and incomplete work do not count as autonomous completion. Public pending-business facts override the recent-list completed label, not the stored Run state. Planner guidance distinguishes related material from the actual required source type; this remains model guidance, not semantic validation. See DR-0088 and its Evidence.

## DR-0087 Same-Task Follow-Up Stages

The existing atomic Task transition now supports a terminal current Run's follow-up goal as well as an unfinished Branch. No separate runtime or fork tree is added. Task identity and immutable parent remain; a new bounded Run carries both parent and original-goal context without inheriting old findings as evidence. Output restrictions remain inherited, execution authorization defaults to manual. The Task GET projection adds original goal and per-stage instruction. See DR-0087/Evidence for scope and limitations; old independent follow-up Task descriptions are superseded.

## DR-0086 Bounded Autonomous Readonly Tasks

TodoBatch submits independent original Run starts, with a durable per-Run execution_policy. The browser does not execute workers or invent confirmation receipts.
HarnessRuntime still compiles TopologyAdmission per validated plan. Automatic readonly Runs dispatch ready, never-attempted Branches through the existing scoped Worker reservation/merge path; source gates, budgets, versions and contribution ledgers remain authoritative.
No persistent cross-Task batch, queue or multi-instance coordinator was added. Up to three UI tasks can overlap; each admitted wave is bounded to three Workers. The model, failure and output policy remain per Task.
Evidence may come from current Result or explicitly labelled same-Run retained ArtifactVersion. Worker source counts now use Branch verified-ref unions. See DR-0086 for restart and semantic-coverage limitations.

## DR-0085 Shared Reference Shell

The root adds UnifiedWorkbench around the existing controller hooks. Three presentation spaces share the same file index, Task/Run client and specialized evidence/action controls.
The recent list groups the latest twenty Run records by task_id; it is not a scheduler. No service, store, source scope, worker authorization or API changes.
The evidence view reads public Result anchors and Branch-bound resolutions. Worker ambiguity without a decision returns to receipts, not fabricated recovery. See DR-0085 Evidence.

## DR-0084 Static Capability Showcase

The offline showcase is documentation, not a runtime selector or a replacement workbench.
It replays original-UI screenshots with explicit fixture/live-fixed-rule provenance; navigation sends no API requests.
ResultView adds a neutral passed-check/no-analysis message without changing the deterministic authority predicate, source state, store or APIs.

## DR-0083 User Walkthrough Projection

Root and capability results share the saved-version fallback only when no file/effect receipt exists and narrative disposition is not rejected/supplemental. Current results and deterministic outcome gates retain precedence.
The existing collaboration dialog joins Worker and Contribution by both worker_run_id and branch_id for display; unmatched contributions remain visible. No ledger records are merged.
Dispatch now fails closed on an empty server ready set and requires waiting_input. No backend, persistence or protocol changes. See DR-0083 and its Evidence.

## Concise Waiting Projection (2026-10-22)

DR-0082 consolidates repeated waiting explanations and simplifies graph labels only.
Branch identity, WorkUnit dependencies, decision authority and receipt adoption are unchanged.
Grouping downstream names is not a scheduler change. No Runtime, store or API changes.

## Delivery-First Root (2026-10-22)

DR-0081 reorders the root projection only. Artifact/Effect facts precede execution records;
all unfinished Run branches remain frontstage, while ordinary successful records may fold.
No controller, storage, protocol or permission changes. See its Scenario/Evidence.

## Reference-Led Presentation (2026-10-22)

DR-0080 only changes existing projections: completed-only root delivery rows are omitted;
file outcomes have one capability entry; collaboration receipts disclose detailed counts.
Unfinished branches remain, including cross-round work. No Runtime, storage or API changes.

## Bounded Preferences and Recovery (2026-10-20)

DR-0079 adds optional format_style to the fixed personal-text input. A deterministic
separator choice changes only the isolated text copy. Absent values serialize as
the prior contract. Browser-local preference storage never changes authorization.
Old draft retrieval reuses versioned edit_draft, adding a new version, not rewriting
history. Recent pending filtering is a GET-list projection. No new Runtime or route.

## Saved-State Handoff (2026-10-19)

DR-0078 is frontend-only: an enriched local text export of office_action saved fields,
with transport/editor guards. It does not dispatch, approve, notify, persist a new
ledger or change the eight-module architecture. See its Scenario/Evidence and the
[design package](deliverables/copilot-20261019/index.html).

## Case-Based Copilot Review (2026-10-10)

DR-0077 changes only OfficeActionWorkbench presentation: nearby source review,
current-revision change disclosure, explicit judgment-only outcome, and transport
unknown-state wording. No change to Loop/Swarm, authority, Runtime or persistence.
See [decision](decisions/DR-0077-case-based-copilot-review.md) and its Evidence.

## Calm Root Projection (2026-10-10)

DR-0076 only refines compact root disclosure, terminal inactive controls and single-round navigation.
The full capability record, server state, evidence resolution and Worker protocol are unchanged.

## Focused Workspace (2026-10-08)

[DR-0074](decisions/DR-0074-execution-detail-disclosure.md) adds root-only execution disclosure.
Its local compact flag does not alter Runtime, Snapshot normalization, controls or the capability detail view.

DR-0073 changes browser layout only: optional activity pane, contextual directory and collapsed
submitted-task settings. Task/Run/Snapshot and action/Worker authority are unchanged. Closing
auxiliary content does not disconnect SSE or cancel work; main errors/decisions/results remain.
See [contract](decisions/DR-0073-focused-workspace-disclosure.md) and [evidence](evidence/DR-0073-FOCUSED-WORKSPACE-20261008.md).

## Unified Workbench Integration (2026-10-07)

[DR-0072](decisions/DR-0072-unified-workbench-and-response-ownership.md) integrates the remote
single-action slice with the local Loop/Swarm improvements. Both entry routes share the existing
task context and blank-task choice. Action Runs show their existing action surface, not synthetic
Loop progress or generated-file results. This does not merge action-control and Worker decision authority.
Browser requests retain their originating session generation; success, error and conflict refresh must
belong to that generation before updating the view. The parent also rejects obsolete-session receipts.
This is frontend response ownership, not server cancellation or an additional permission ledger.
The contract is Limited Verified for shared entry, tested response isolation and compatible coexistence.
The final full-browser rerun after two additional navigation-race fixes passed all 149 tests;
the final type check and webpack build passed. This does not establish Worker-human decision recovery
or exhaustive network-race coverage; exact receipts and prior failures remain in Evidence.

## DR-0070 single-action extension

The same workbench now accepts explicit `ActionInput` in the existing Run start
contract. A server-owned deterministic policy produces `office_action`, and
versioned `/action-controls` persists its state, event and idempotent receipt via
the existing store. This uses modules 2, 4 and 8; it starts no Planner/Analyst or
Worker and adds no external Tool Gateway. Six operations create bounded text, human decision notes or
isolated test records, never production office writes or verified Artifacts.
Open nonterminal action snapshots restore as saved, without loop replay.
The research architecture below remains specific to ordinary instruction Runs.
See [DR-0070](decisions/DR-0070-single-action-boundary-workbench.md) and
[DR-0071](decisions/DR-0071-demo3-editable-drafts-and-human-judgment.md).

DR-0071 adds strict compare_materials input, edit_draft and record_decision
controls without a new route. Editing retains source text and every saved draft
version. A human choice binds both materials, explicit first/second selection,
rationale, Owner and current versions. The browser projects recent action Runs
from the existing Owner-scoped list and reopens them with GET; this does not
resume work or provide a complete task history. Handoff text is a local download,
not an approval, notification or Connector receipt.
## Read-only Source Counts (2026-09-22)

[DR-0069](decisions/DR-0069-readonly-source-counts-and-reviewable-coverage.md) extracts pure fixed-release
source analysis from file rendering. The shared Analyst invocation may supply scoped `readonly_context`
and reject supported explicit count conflicts without an Effect, Artifact or automatic retry. It uses only
the supplied complete four-file product bundle; missing scope establishes no whole-product authority.
Ordinary accepted prose remains model-only/review-required. The file-generation reconciliation is unchanged.
Workspace XLSX preview/model input now share a 240-row window and text input uses the existing 30000-character
preview window, retaining the 120000-byte material ceiling. No paging, multi-sheet completion or semantic-use
claim follows. Downstream prompts distinguish original text/cells from metadata and allow per-parent findings.

## Result Reading and Independent Acceptance (2026-09-22)

[DR-0068](decisions/DR-0068-result-reading-and-independent-task-acceptance.md) changes only result
presentation and verification tooling. Saved analysis uses a neutral label; ordinary evidence is
disclosed on demand, but all authoritative pending/deferred findings remain visible. Passed finance
file explanations are secondary; failures, amounts, scope, purpose and review boundaries remain.
No Runtime/API/state transition change. Two real-provider runs include a numeric-error counterexample
in an adopted read-only contribution: scope/location adoption is not semantic verification.
The independent download audit is offline acceptance tooling, not a new Runtime semantic gate.

## Task-first Presentation (2026-09-22)

[DR-0067](decisions/DR-0067-task-first-progressive-disclosure.md) consolidates the existing browser
projection, not the Runtime. One delivery list replaces duplicate Branch/Artifact summaries. Result
and version inspection hide the progress surface while preserving its local state and restoring focus.
Collaboration prioritizes the actual DAG; detailed handoffs and reviews share the existing receipts
disclosure. Critical business failure and incomplete DecisionRequest warnings remain frontstage.
No API, policy, storage or model invocation changes; no new human-decision authority.

## Reviewed Handoffs (2026-09-22)

[DR-0066](decisions/DR-0066-reviewed-handoffs-and-output-agreement.md) extends the same bounded runtime.
Output preference is validated before start, then frozen as server policy. New Run contracts opt into
reviewed handoffs; legacy snapshots keep legacy behavior. The same Analyst interface receives a duty
derived from actual direct-parent inputs, not a fabricated new Agent or distributed process.
`collaboration_review.py` binds one model assessment to each provided Contribution and located source
findings. Conflicts or insufficiency withhold the dependent candidate, preserving adopted siblings.
Model verdicts are not independent semantic checks. Review receipts live in Snapshot worker records,
not a new durable human-decision ledger. Target-only structural repair permits one separately budgeted
call, guarded by control, deadline and WorkUnit state. No business approval or external action is added.

## Output Policy and Handoffs (2026-09-21)

[DR-0065](decisions/DR-0065-output-policy-and-scoped-dependency-handoffs.md) freezes a bounded
`contract.output_policy` at Run start. Explicit no-file instructions suppress fixed adapters before
input freezing or writing; compiled write units become read-only verification. Same-Task continuation
cannot relax a parent's `analysis_only` policy. This is not a general natural-language permission engine.

The public Worker path supplies each dependent Analyst with only its direct parents' adopted summaries,
Contribution IDs, Artifact versions and approved source refs. Server checks bind these to the current
Owner/Task/Run, source revisions and downstream scope before reservation. Summaries are untrusted model
context, not original evidence; existing source/Anchor/reconciliation gates still govern adoption.
WorkUnit input IDs describe the reserved input; Contribution input IDs describe supplied model context
only when the model was called. Empty new fields are omitted to preserve historical immutable digests
and WorkUnit CAS payloads. An empty-wave idempotent replay reconstructs the original wave, not today's
ready set. No distributed execution, semantic-use guarantee or multi-instance ownership is introduced.

## Demo 1/2 Reliability (2026-09-20)

[DR-0064](decisions/DR-0064-demo12-reliability-and-bounded-narratives.md) extends the existing
deterministic-result reconciliation to onboarding, finance and release metrics. Unmatched prose is
unknown, and even matching numeric prose remains supplemental. The model payload supplies per-round
input-coverage receipts, not proof of semantic or whole-document analysis. Adaptive admission now
persists ready Branch IDs before confirmation; execution ledgers still begin at explicit reservation.
Worker waves resume/freeze active time, preserve post-call rejection receipts and accept up to
96 x 6 aggregate anchors. Numbered requirements may bind validated dependent units as well as roots.
No new product, distributed runtime, external-action authority or Demo3 integration is introduced.

## Integrated boundary projection (2026-09-12)

[DR-0063](decisions/DR-0063-integrated-copilot-boundaries-and-swarm-facts.md) adds a pure
`projectCopilotBoundaries` projection in the existing capability progress view. Selected Snapshot
facts explain evidence choice, incomplete decisions, bounded dispatch/retry and failed business gates.
This is not an authorization engine; the existing server owns permissions and control. Swarm summary
counts Worker receipts separately from Contribution adoption. Ready Branches show awaiting dispatch,
not executed work; displayed confirmation sources belong to that ready set. Loop, Task history,
source revision controls and the in-process Worker runtime remain unchanged.

## Reference-aligned UI projection (2026-09-11)

[DR-0061](decisions/DR-0061-reference-aligned-capabilities-and-evidence-choice.md) changes only browser
projection and review interaction. `CapabilityProgress`, `CapabilityExecutionRecord`, and
`CollaborationOverview` read the selected Snapshot; `EvidenceReviewDialog` uses authoritative
DecisionRequest/Resolution IDs and native, initially unselected radios. Nested legacy packets cannot
override top-level revision/state; `stale` remains closed. A terminal decision records a location,
not continuation. No new Runtime, endpoint, database schema, distributed worker or external action is
introduced. Demo 3 HTML is an isolated Draft, not a registered product scenario.

The follow-up acceptance pass resets the capability tab and hash explicitly on new-task actions,
including repeated null-Run drafts; no Task or control request is created. Evidence choice projects
Resolution title/summary as an unconfirmed claim. Playwright uses `.next-playwright` independently
of the interactive dev build. A real run exposed a remaining coverage boundary: model inputs are
capped at 12,000 characters per text file even when the browser can preview more. See the
[acceptance evidence](evidence/DEMO12-SELF-TEST-ACCEPTANCE-EVIDENCE-20260911.md); full-source semantic coverage is not guaranteed.

The next visual pass adds a local disclosure of `contract.goal`, a roomier draft composer,
adaptive Branch widths and a fixed evidence-choice action bar. The visible selection is local UI
state, not a DecisionRecord; only the existing versioned decision command records approval.
No Runtime, API, persistence or model-input policy changes. The separate
[research library](reports/copilot-research-library-20260911/index.html) is a design evidence collection,
not an implemented risk engine or proof of human-AI performance improvements.

## 1. Current vertical slice

```text
Browser: unified file manager + task composer + trace
  -> GET /v1/harness/workspace
  -> GET /v1/harness/workspace/files/{file_ref}
  -> POST user instruction + loop bounds
  -> POST one terminal Branch continuation into a child Run
  -> POST explicit admitted read-only Worker wave
  -> POST versioned pause/resume/steer/stop/rollback controls
  -> named SSE + Snapshot reconciliation

FastAPI Harness
  -> BenchmarkWorkspaceCatalog
  -> HarnessRuntime
       -> OpenAI-compatible Planner
       -> server Policy Compiler + Plan Validator + Topology Admission
       -> admitted deterministic office adapter + run-workspace Artifact Verifier
       -> OpenAI-compatible Analyst
       -> Result/Citation Validator
       -> server-owned Branch DAG + branch Evidence Gate + bounded Loop Controller
       -> explicitly confirmed, in-process Branch-scoped Analyst Workers
       -> server adoption gate + deterministic contribution merge
       -> append-only logical ArtifactVersion + TaskCommit pointer/restore
       -> isolated real office Artifact store + Owner-scoped download
       -> HarnessStateStore
            -> PostgreSQL snapshots/receipts/artifacts/commits when selected by STATE_STORE_MODE/DSN
            -> process-local memory when explicitly forced or no DSN exists in auto mode
```

Only `health_router` and the Harness router are mounted. Legacy conversation,
Task, Demo2, Run/Gate, quote and Customer A runtimes are not initialized by the
current product app.

## 2. Data trust boundary

The pinned source is FORTE commit
`345c1ec1487139db9dd319787fa9405ba85d1869`. The active
`public-suite-manifest.json` declares 15 task records and 96 input files.

`BenchmarkWorkspaceCatalog`:

1. validates manifest schema/totals and every declared task/input byte;
2. rejects duplicate/undeclared paths, path escape, symlink, size/hash drift,
   archive explosion and unsupported active content;
3. exposes only input files as business-labeled stable refs;
4. produces bounded table/document/PDF/text previews;
5. never executes macros/scripts or loads external resources;
6. gives the Planner safe metadata for the complete input index, then gives the
   Analyst bounded text only for refs selected and approved in the current round.

Public projection excludes task instructions, rubric, solution, grading,
filesystem path and SHA-256. `task.md` is provenance, not hidden context.

## 3. Workspace and task contract

The public workspace identity is fixed as `forte-public-office`. The browser may
search, filter and preview files, but those actions do not constrain Agent scope. A start
request must contain:

- workspace id;
- Owner-scoped idempotency key;
- expected version 1;
- a 3-2,000 character user instruction;
- 1-24 rounds, 1-24 files per round, 2-60 model calls and a 20-14,400 second deadline.

Defaults are 12 rounds, 16 files per round, 30 model calls and 7,200 active
seconds. The larger bounds remove the historical fixed-three-round assumption;
they do not remove explicit stop, model-call, file or active-time governance.

The server freezes all 96 allowlisted input refs, `scope_mode=whole_workspace`
and loop bounds in the Run Snapshot. Client-owned `selected_file_refs` are not
accepted. During a Run, the UI freezes the task composer rather than pretending
new text would affect the active contract.

### 3.1 Task identity and bounded continuation

`task_id` identifies the business task; `run_id` identifies one bounded execution.
A browser “new task” action is deliberately not a Task record. It closes the
selected EventSource and clears the client projection while leaving the previous
server Task/Run unchanged. Only a later accepted `POST /v1/harness/runs` creates
the new Task and its first Run. A session-scoped draft marker prevents automatic
old-Run restoration after refresh, but it is not identity, persistence authority
or a server-side conversation.

A first Run starts at `run_sequence=1`. A terminal `completed/stopped/failed` Run
with an unfinished Branch may accept an Owner-scoped, versioned and idempotent
continuation command. The service creates a new Run under the same `task_id`, sets
`parent_run_id`, carries exactly one `carried_branch_id`, records the latest base
Artifact/Commit pointers and freezes the current Workspace revision. The child
does not copy model prose as authority: its first evidence scope is exactly the
selected Branch's `missing_file_refs`, or its approved inputs when no missing set
exists. The parent Snapshot, events and versions are never rewritten.

The child publicly exposes `recheck_file_refs` and whether the Workspace revision
changed. A changed revision means the selected Branch must be re-read; it does not
automatically invalidate or mutate the parent.

`DR-0054` adds a deliberately small owner-scoped Task Ledger above those immutable
Run Snapshots. `TaskRecord` stores only the Task version, Workspace identity/revision,
current Run/sequence/parent and timestamps. It does not duplicate Branch, Budget,
Event, ArtifactVersion or TaskCommit arrays. `GET /v1/harness/tasks/{task_id}`
follows the authoritative current pointer and derives current status, current
Artifact/Commit and at most the latest 100 lineage items from Run Snapshots. A
missing Task/current Run or an inconsistent identity fails closed rather than
creating an `unknown` public state.

There are now two concurrency domains. `run.version` protects controls within one
Run; `task_version` protects cross-Run current selection. Initial start and
continuation atomically commit Task, Run and start idempotency receipt through
`HarnessStateStore`. Continuation also writes an append-only Task receipt and must
match both expected versions, so sibling requests cannot both become current.
This is not a cross-tenant identity service, Task list, arbitrary pointer switch,
queue/lease, multi-instance coordinator or infinite Run resume.

`DR-0055` adds an independent but Branch-bound WorkUnit/Contribution ledger below
the Task boundary. The full validated Branch DAG is projected before dispatch;
each WorkUnit owns only execution state, attempt, reservation and latest-candidate
references, while Branch remains authoritative for business goal, dependencies,
approved sources and Evidence Gate. Each Worker return appends an immutable
Contribution. A returned candidate becomes part of the normal ArtifactVersion /
TaskCommit history only after source, Anchor and Branch Gate checks.

Memory and PostgreSQL implementations enforce Owner/Task/Run/Branch scope,
append-only candidates, monotonic versions and parent Run CAS. Reservation and
model-call budget are committed before dispatch. After a PostgreSQL restart, a
committed Worker reservation preserves the validated Branch DAG,
TopologyAdmission, completed Contributions and artifact history; an unconfirmed
in-flight unit becomes `checkpoint_recovered_in_flight_worker` and is never
auto-replayed. A new idempotency key plus the current Run version can explicitly
retry only that recovered unit. This is a local read-only execution ledger, not a
durable queue, Worker lease, remote execution service or multi-instance scheduler.

Runtime construction accepts `STATE_STORE_MODE=auto|memory|postgres`. `auto`
uses PostgreSQL only when a non-empty `DATABASE_DSN` exists; `memory` explicitly
ignores a stale DSN, and `postgres` without a DSN fails closed. The Windows demo
launcher uses the non-empty `memory` mode for fallback because an empty parent
environment variable is not a reliable `.env` override across `Start-Process`.
Health `checkpoint/task_store`, not launcher text, is the final persistence fact.

## 4. Planning and analysis ownership

The Planner returns strict JSON business intent. It does not own file identity,
source allowlist, side-effect scope, human gate or execution fact.

The server compiles the candidate into a `HarnessPlan`:

- read/inspect/verify intent maps to no side effect;
- result intent may map to `run_workspace_write`, which remains a server-owned
  write intent and is not execution evidence by itself;
- external-action preview requires the server-owned human-gate policy;
- units, dependencies, cycles, per-round refs, tools, artifacts and gates are
  validated deterministically.
- every validated unit becomes a stable server-owned Branch with dependencies,
  evidence state and human-gate state; model output cannot assign Branch identity
  or completion.

For instructions that contain an explicit marker plus a contiguous numbered
`1..N` requirement list, the Runtime also requires Planner accounting for each
item (`N <= 12`). `planned` binds one unique validated root or dependent unit, `deferred` carries real
allowlisted candidate refs that did not fit this round, and `uncovered` carries
no fabricated ref because the frozen index has no recognizable source. The
private accounting table is validator input; the public Plan exposes only
`units[]`, `deferred_requirements[]` and `uncovered_requirements[]`. If the
server file cap removes a complete root unit, it converts that item to deferred
instead of silently losing it. An internal short text-heading
`planner_search_hint` improves file discovery but never enters the public
Workspace, Snapshot or Analyst evidence.

After that validation, `TopologyAdmission` deterministically chooses the smallest
safe route from `single_controller`, `fixed_workflow` and
`adaptive_readonly_workers`. It uses validated unit breadth/dependencies, frozen
source-group/format facts, remaining model-call/time budget and side-effect/human
gate facts. Same-function structured sources, more than three independent roots,
insufficient budget or any side effect stay on a conservative route. Admission is
persisted before execution and never proves time, cost or quality benefit.

Only `adaptive_readonly_workers` pauses for explicit confirmation. The Worker API
accepts at most three server-ready Branches per wave, reserves their model-call
budget before dispatch and invokes the existing Analyst once per Branch with only
that Branch's approved refs. Returned contributions are candidates. Out-of-scope,
unanchored, ambiguous, failed or reconciliation-rejected contributions remain
receipts but cannot enter the shared result. Adopted findings are merged by server
rule into the normal append-only ArtifactVersion/TaskCommit history; dependency
completion exposes a later ready wave. This manager is process-local and has no
lease, queue, recursive spawn or cross-instance coordinator.

After the Plan Validator accepts a plan, the Scenario Effect Gate may admit one
of twelve fixed, server-owned local office capabilities by matching the original
user instruction and the frozen FORTE input set. This is not a hidden Scenario
selector and the model cannot name a validator into existence. The adapter reads
only Catalog-approved bytes, writes new CSV/Markdown/DOCX/ZIP files into the
isolated Run Workspace, runs a deterministic validator, stores immutable file
metadata and emits an EffectReceipt. TC-03/08/09 remain explicit
`blocked_external_boundary` because their SQL/Web/cron dependencies are not
authorized. The original FORTE bytes are checked before and after the gate and
are never modified.

Each round's Planner receives the current question, safe metadata for remaining files,
budget and any accepted steer instruction. A rejected candidate may be repaired
once within the same budget; rejection and retry are ordered facts. The server
also caps the union of model-selected refs at `max_files_per_round`, preserving
the model's highest-priority order and repairing dependencies. The Analyst
receives the user instruction, validated public plan and safe content only for
that approved round. It may return up to 96 findings with approved refs, a short fact,
separate impact, optional structured human-decision options, verbatim quote
candidates and `review_required=true`. The Runtime ignores model-supplied
locations, uniquely resolves each candidate against that same bounded safe
content, and publishes server-owned `evidence_anchors`. Every newly adopted
Finding needs at least one Anchor. Citation membership and source location are
checked; semantic truth, completeness and arithmetic are not. If the first
strict text match has no candidate, the resolver may ignore safe-Preview layout
whitespace and punctuation while retaining a character-to-line map. This fallback
requires at least 12 normalized characters and exactly one position; repeated
matches remain `ambiguous`, so it is not fuzzy or semantic matching. After Anchor
resolution, a Finding whose verified `observed` dates all fall outside an explicit
Chinese month/day window in the instruction is omitted with
`analysis_scope_filtered`. A model-proposed human review without any exact
`contradiction` Anchor is removed with `decision_gate_suppressed`; neither rule
weakens file-scope or Catalog-integrity fail-closed checks.

The production Analyst has a separate 180-second HTTP timeout and requests at
most 12,000 output tokens. Its model-owned draft omits server IDs, Branch facts,
anchors and resolutions. The prompt keeps complex output compact at no more
than two candidate Findings per root unit and one per dependent unit, with a
prompt-level total no greater than 24; the public/server contract still accepts
up to 96 and the Runtime never silently truncates an accepted result. Output
length exhaustion, invalid JSON, schema mismatch, Provider timeout/response,
Branch binding and source-location rejection are classified separately.

The browser initially collapses the result after three findings only to control
visual density; “查看其余 N 条发现” expands the remaining server-returned items.
That presentation choice is not an analysis cap and must never truncate the
Snapshot, ArtifactVersion or Worker contribution.

If the first Analyst output fails strict structure, Branch binding or unique
source location, the Runtime records `analysis_structure_rejected` or
`analysis_validation_rejected` and permits at most one new Analyst call within
the same budget; the browser never receives rejected prose as an adopted result.
The resolver records `exact`, `ambiguous`, `unavailable`, `stale` or `rejected`
for each quote. Source revision changes produce `stale`; a server-recomputed
candidate mismatch produces `rejected`. A valid subset is adopted with
`analysis_partial_adopted` and an append-only partial ArtifactVersion. Unresolved
Finding/Resolution facts pause only their bound Branches. If neither attempt
yields a usable Finding, the Runtime preserves Plan/Branch/call facts and pauses
with `next_step.recovery_kind=source_location`; repeated schema failures use
`analysis_output`. If another round does not fit the budget, the same facts end
as `stopped/bounded`: the terminal Run is not resumable, but its candidate Branch
may seed a same-Task child Run whose first scope is that Branch's missing/approved
refs. Out-of-scope references
remain a fail-closed security error.

The Evidence Gate compares referenced files with each Branch's approved set. It
alone decides which branches are `completed`, `waiting_input` or stopped, and
then decides the Run state; the model does not write either fact. When more than
one branch could close a gap, the server pauses before spending another round.
The user selects one waiting `branch_id`; the next round is scoped only to that
Branch's `missing_file_refs`, while unselected branches remain waiting. The Plan
Validator requires all confirmed refs to remain in the plan, so confirmation
cannot silently become unrelated workspace exploration.

The deadline is an active execution budget, not Run wall-clock age. The default
is 7,200 seconds and the public bound is 20 to 14,400 seconds. The Runtime freezes
`budget.elapsed_ms` when it enters `waiting_input`, applies a user pause or
reaches a terminal state, then resumes from the accumulated active elapsed at a
legal Branch resume. Human reading time therefore does not consume model work
budget. The model-call and round caps remain separate, and the deadline still
blocks only a new call rather than hard-cancelling an in-flight HTTP request.

Each completed round creates an independent append-only logical evidence-brief
ArtifactVersion. A successful final Gate creates a separate TaskCommit that
selects the latest verified version; it does not mutate that version to express
commit state. A versioned/idempotent `rollback` verifies an existing immutable
record, creates another TaskCommit and moves the current brief pointer. It never
deletes history or changes a FORTE source file. Final `follow_ups` remain
suggestions until a user explicitly starts a separate Run.

## 5. State and streaming

The Snapshot is authoritative. Named events are a readable ordered projection:

```text
workspace_index -> round_started -> planning_started -> planning_completed
-> optional plan_validation_rejected/retry -> plan_validation
-> optional deterministic_office_tool_started
   -> run_workspace_artifact_written
   -> deterministic_verification_completed
   or scenario_effect_failed
   or scenario_effect_bounded
-> analysis_started -> analysis_completed -> result_validation -> evidence_gate
-> optional branch-selected human resume -> next round or loop_committed/loop_budget_stopped/loop_stopped
-> optional artifact_version_restored after terminal human restore
```

Each event increments sequence and state transition increments Snapshot version.
The client applies Snapshot monotonically, reconnects from `after=N`, then uses
final GET reconciliation. A transport animation or configured model name is not
evidence that a model call occurred; only `HarnessModelReceipt.called` is.

Control commands use expected version and owner-scoped idempotency. Pause and
stop apply at safe points between calls; steer applies to the next round;
rollback applies only to a terminal committed Run. `HarnessStateStore`
atomically stores the accepted Snapshot and receipts, optionally with new
append-only ArtifactVersion/TaskCommit rows. Initial start and cross-Run
continuation additionally use one aggregate commit for the minimal Task record,
Run, start idempotency and optional Task continuation receipt. On PostgreSQL startup, terminal and
paused Runs plus their independent artifact history are restored. An ordinary
interrupted round removes its uncommitted Branch records, appends
`checkpoint_recovered` and pauses at the last completed round. A round with a
committed Worker reservation instead retains its validated Branch DAG,
TopologyAdmission, completed Contributions and artifacts, and marks only the
unconfirmed in-flight WorkUnit as checkpoint-recovered failed. Neither path
automatically replays model calls. The
browser restores its known Run id, or discovers the most recent nonterminal
Owner Run via `GET /runs`. When a Task pointer is known, Task GET identifies the
authoritative current Run and marks a rendered parent as historical. A continuation
409 keeps the parent and its SSE generation intact until the user opens the current
Run. Memory fallback does not survive an API restart.
`X-User-Id` is not signed authentication, and there is no multi-instance lease
or notification channel.

Long fixed Scenario Effects do not execute their synchronous builders on the
FastAPI event loop. The Runtime first verifies and freezes the exact allowlisted
bytes and safe previews, persists `deterministic_office_tool_started`, then runs
the builder through `asyncio.to_thread`. TC-04 freezes 46 inputs: 44 project
files plus PRD and technical-design context. The worker cannot re-read the live
Catalog. An in-process `(owner, run, capability)` claim prevents duplicate
dispatch while the first effect is active; Artifact IDs and receipts remain
server-owned.

This preserves health, Run GET, workspace browsing and SSE responsiveness while
the roughly one-minute test subprocesses run. It is still a single Controller
with an in-process worker thread, not a Scheduler/Worker implementation. A
process restart cannot continue the thread or its subprocess; PostgreSQL only
recovers the last committed Snapshot and pauses according to the existing
checkpoint rule. `scenario_effect_failed` records failure without fabricating an
Artifact or durable tool-execution receipt.

Run Workspace Artifact metadata and EffectReceipts are part of the authoritative
Snapshot. Artifact bytes are stored outside the public FORTE tree in an isolated,
Owner/Run-scoped directory and are rechecked against the private digest before
download. PostgreSQL restart restores the metadata through the Snapshot; the
separate Artifact store preserves the bytes on the same host. This is not an
object store, a general Tool Gateway, multi-host durability or transactional
coordination between database and filesystem.

`EvidenceResolution` and human decisions are currently nested in the authoritative
Snapshot JSONB. This preserves records committed before a restart, but is not an
independent append-only decision ledger and has no database-level source-revision
or compare-and-swap constraint. An interrupted running round is still discarded
by the recovery policy; only completed rounds and their artifacts are restored.
DR-0032's real PostgreSQL 17.11 sequential Runtime gate verifies that an open
three-candidate DecisionRequest survives restart, accept resumes only the bound
Branch, v1 remains immutable and v2 is appended, and the final Snapshot survives
another restart. This still does not establish an independent decision ledger,
database CAS or multi-instance safety.

## 6. Frontend architecture

The root page keeps three independently meaningful regions:

- file-manager rail: a collapsible hierarchy projected from server-owned
  `folders[]/display_path`, plus search, type filters and safe file opening;
- work area: task composer, loop contract, safe preview, round canvas, evidence
  gaps projected as Branch lanes (Branch -> current material -> Evidence Gate ->
  next action), server-backed task-branch state, branch-specific continue decision,
  immutable result history, restore actions, verified Run Workspace files with
  deterministic checks/downloads, cited brief and a full-page issue
  review surface for Gap, Branch, Finding and next-task proposals;
- activity pane: current phase, budget, ordered events and model adoption receipts.

The UI shows business facts and recovery actions, not internal protocol. A
citation is an interaction: it selects and opens the referenced file preview.
The frontstage now separates two projections of the same Runtime. A recent-task
drawer groups the Owner-scoped Run list by `task_id`; this is a bounded discovery
view, not a browser-owned Task database. Opening an item first checks Task GET for
the authoritative current pointer and then loads that Run Snapshot. A historical
Run remains inspectable but is read-only and never receives SSE. Only the current
nonterminal Run reconnects from its own `last_event_sequence`. A child Run may
restart version and sequence at 1, so browser monotonicity applies only within one
`run_id` and the previous transport is closed before a switch.

The root remains the Workspace surface: safe files, task input, current result,
review and operational Loop controls. `/agent-capabilities` is a second
projection over the same selected Task/Run/Snapshot. It no longer renders the
complete Loop and Adaptive organization views simultaneously. The default
`execution progress` panel deterministically summarizes status, the primary open
DecisionRequest, Branch completion/waiting counts and the current ArtifactVersion.
A disclosure reveals Task Contract, parent/child Run, rounds, Branch Evidence Gate,
controls and immutable history. A peer `collaboration method` tab projects
`topology_admission`, `branches[]`, `work_units[]`, `worker_runs[]`,
`contributions[]` and `artifact_versions[]`, with the full Worker ledger collapsed
by default. Evidence decisions open the existing focused review surface. Every
panel switches to the same historical Run and becomes read-only together. The
existing full-screen Adaptive workbench can still be opened as an operational
detail from the root, but it is not the Demo 2 product identity. None of these
projections creates another scheduler or hard-coded Demo path, and Worker
conversations/raw provider responses never become separate user-facing chat panes.

The 07-16 Demo 2 identity remains a future smart work cockpit with a real task
queue and server-owned routing among Tool Call, Single Agent, Fixed Workflow and
Adaptive Swarm. There is no public queue/dispatch contract or cockpit route in
the current system, so no placeholder is rendered as if that surface existed.
The Artifact area independently shows whether the model call happened, whether
its output was adopted, whether a deterministic local effect passed, what file
was written and which side effects did not occur. It never collapses these into
one green “completed” state.
When every Run Workspace Artifact is verified but the Loop still waits on an
audit-location Gap, the work area renders the outcome before Branch/Gaps and says
“成果可用，审计待补充”. Gaps with the same candidate source refs and failure detail
may be grouped into one user-visible audit item only in this state; different failures
in the same file remain separate. The grouping is client projection; server Branch
IDs, versions and recovery controls are unchanged.
The issue-review surface reuses the same preview route and organizes authoritative
Snapshot facts as Agent proposal -> server record -> human review. For Findings,
it first separates fact, impact and the required human action, then renders the
server-owned Anchor roles beside the actual safe Preview and jumps to highlighted
text/table rows. A structured decision exposes mutually exclusive choices and
user feedback. The Agent recommendation stays hidden until the user selects an
initial option and asks to compare. Accept/decline/defer first become a versioned,
idempotent DecisionRecord bound to Finding/Resolution/Branch. Accepting a business
option then creates a new read-only Run; accepting an ambiguous source position
steers and resumes only its current waiting Branch. Closing a pending sheet exits
the modal immediately and then attempts a versioned defer; a 409 or transport
failure remains a visible non-blocking error and cannot be called a recorded
decision. None of these operations edits the source. The
browser never derives a location from claim text. A budget-stopped recovery view
similarly creates a new Run for one unresolved Branch objective and never sends
`resume` or `steer` to the terminal Run; prior ArtifactVersions remain attached
to the old Snapshot. A Gap without an Anchor is presented as an Agent execution
gap, not a source-file defect: the sheet derives structure/location/coverage type,
attempted refs and model adoption from Snapshot facts, keeps feedback optional,
and exposes “retry only this Branch” as the primary nonterminal action. No Anchor
means no invented row number or highlight.
The front end does not treat every waiting Branch as the same human job. A
retry-only `source_location/analysis_output` state puts one recommended Branch
resume first and collapses optional clues, stop reasons and Preview. An
`ambiguous` EvidenceResolution instead explains why a human is needed, requires
one explicit candidate choice and disables accept until that choice exists. This
changes information order only; version, idempotency, budget and recovery remain
server-owned.
An explicitly deferred requirement is shown separately from the current Plan
units and from uncovered material, with one real Branch-resume action. In the
collaboration view, a waiting Adaptive Snapshot with no
`next_step.ready_branch_ids` shows guidance to return to progress and cannot
render a Worker-dispatch action for an empty wave.
This is not a source-file Diff or semantic verification. Proposal context is
explicitly not a per-proposal citation. Preview security and result-review
boundaries remain available without turning the primary page into an
architecture document.

DR-0037 adds artifact-level semantics without widening the Tool Gateway. A real
Run Workspace Artifact may carry `covered_period`, `statistic_basis`, `purpose`
and `record_count`; `source_file_refs` then names that file's content sources,
while the EffectReceipt retains the whole fixed-adapter context. For TC-05 this
means the two 2026 CSVs no longer inherit three-period source/check claims, and
only the cross-period note owns the three-period comparison. These fields are
service-owned deterministic facts, not model narration or a general finance
ontology. The larger review typography changes only the browser projection.

DR-0038 changes only the browser projection and action hierarchy for
`source_location`. The UI derives verified/unverified/terminal presentation from
server-owned Artifact/EffectReceipt, Run status and Gap facts. A nonterminal
retry-only Gap resumes one bound Branch; a structured Resolution still uses the
Decision protocol, and a terminal Run creates a new same-Task child Run for one
approved Branch rather than reopening itself. Internal
Branch/Gap/Resolution facts remain auditable under progressive disclosure. This
projection does not mutate Snapshot truth or spend budget before an explicit action.

DR-0039 adds optional `deliverable_type`, `key_outputs`, `review_guidance` and
`execution_summary` to the service-owned Run Workspace Artifact. TC-10 uses them
to distinguish a flow-design DOCX from execution: the document and browser state
say that dialing, CRM and SMS are described nodes but did not occur. The fixed
verifier still owns the 13 checks, while the EffectReceipt owns prohibited side
effects and `external_action=none`. These fields do not create a Connector,
Permit, general outbound engine or production compliance approval.

DR-0040 adds optional `key_outputs_label` and `self_test` to the same
service-owned Artifact contract. TC-02 uses them to expose exact file changes,
download commands, declared checks and failure signals without letting the
browser infer code facts from a Scenario name. Its fixed adapter copies all
seven algorithm-013 inputs to a temporary Run Workspace, preserves five contract
files byte-for-byte, modifies the copied config/main entry and adds a bounded
ReAct controller plus tests. Its default policy deterministically walks the
Planner-selected tools through a replaceable `action_policy`; the outer provider
Planner/Analyst are not this internal policy. The verifier compares declared and
executed test IDs and independently rechecks the downloaded ZIP. This does not
prove model-driven action selection inside the project and does not add a general
shell, arbitrary repository support, dependency installation, automatic merge or
OS-level network isolation. Artifact cards keep their own `checks[]` projection,
but Run-level counts and EffectReceipt wording deduplicate repeated `check_id`
values. Two files using one checklist are therefore twelve unique checks, not
twenty-four independent checks.

DR-0041 extends `self_test` with service-owned `test_suites[]`,
`test_manifest_file` and a manifest/collected-set receipt. The fixed TC-04
adapter copies all 44 files under dev-015 `input/source-code`, runs one 117-case
test set on the unpatched copy, applies three real-source fixes, then reruns the
same collected IDs. Each changed file has its own >=80% coverage gate; aggregate
coverage is separate. Artifact and EffectReceipt source arrays allow up to the
96-file Workspace so the 44 real content refs are not truncated. This is a
bounded deterministic adapter, not a general Scheduler/Worker, shell or sandbox.

DR-0042 applies the same inspectable-test contract to the fixed qa-003
dashboard-toolkit adapter. It freezes and copies all 11 public inputs, runs one
71-case manifest through three intentional red stages and one final green stage,
then independently unpacks and reruns the ZIP. The four-file diff and per-file V8
coverage are server-owned facts; the UI projects three suites of 23/20/28 without
inventing IDs. This proves one bounded JavaScript repair effect, not a general
repository executor, automatic PR path or OS-level network sandbox.

DR-0043 adds a generic business-outcome layer without weakening deterministic
Artifact verification. The fixed pm-014 adapter validates four source-table
contracts, derives one 18-row feature ledger and four formal release Gates, then
stores the same `business_gate_outcome` on both Artifacts and the EffectReceipt.
Reason base levels come from the PRD rule cells, while risk totals and all user-
facing counts are recomputed from the ledger; unknown/ambiguous levels and any
count mismatch fail closed rather than falling back to sample constants.
`verifier_status=passed` means the source/formula/file checks passed;
`business_gate_outcome.status=failed` independently means the source-derived
release conditions failed. The browser projects both rather than converting a
business failure into an Artifact failure or hiding it behind a green check.
This is not a general rules engine, release executor or configuration writer.

DR-0044 reuses that separation for the fixed Legal-020 auxiliary review. A
source-derived builder validates one rule Markdown and six unique DOCX packages,
parses all 21 rules and produces one assessment for every document/rule pair.
The parser binds principal and agent identity fields to their own subject rows;
package-level media/drawing/pict/embedding/signature evidence is distinct from a
blank signature placeholder. The same `legal_review_outcome` is stored on both
Artifacts and the EffectReceipt, while `business_gate_outcome` holds three legal
review Gates. `verifier_status=passed`, a failed legal Gate and
`human_review_required=true` can therefore all be true at once. An attorney
license string without a Registry/Connector receipt remains `unverifiable`. This
is not legal advice, signature validation, authorization effectiveness or a
general contract-review engine.

DR-0045 adds the same truth separation to fixed hr-001 candidate review without
turning the system into an ATS. A source-derived builder validates two unique JD
DOCX files and five unique resume PDFs, parses 14 BD conditions and 8 text-
evaluation conditions, and produces one assessment for every role/candidate/
condition combination. Each assessment carries both JD and resume source refs,
safe locators and excerpts; identity, education, experience and skills remain
bound to one resume. Missing facts are `unverifiable`, explicit gaps can be
`not_met`, and an explicit JD exception becomes `human_exception_required`.
The same `candidate_review_outcome` is stored on all three Artifacts and the
EffectReceipt, so `verifier_status=passed`, incomplete evidence and a pending HR
decision can all be true at once. The two role reports bind only their own JD
plus five resumes; the joint ledger binds all seven sources. This is not a
general hiring engine, fairness proof, background check, identity verifier or
candidate-notification system.

DR-0046 applies source-derived verification to the fixed Finance-018 adapter.
It validates three unique period workbooks and parses each row into a period,
source file, sheet, Excel row/cell locator, subject, counterparty, direction and
finite ending balance. The two 2026 CSV files and the three-period Markdown are
then parsed again and compared with a fresh recomputation from the approved XLSX
bytes. `finance_review_outcome` is stored on all three Artifacts and the
EffectReceipt. A deterministic pass, one or more cross-period candidates and a
pending finance decision may therefore coexist. Candidate enumeration is an
exact-balance heuristic, not a bad-debt conclusion, accounting policy, payment,
write-off, posting or source-workbook edit.

DR-0047 applies the same source-derived pattern to the fixed Operations-008
process-design adapter. The server freezes exactly one approved Markdown file,
parses each normative fragment into a rule ledger and builds stable node, edge,
guard and terminal records. Graph admission verifies one START, reachability,
terminal closure, identity/recording/debt order, third-party disclosure limits
and rule coverage. The generated DOCX is parsed again and compared with a fresh
source derivation. `outbound_flow_outcome` is stored on the Artifact and
EffectReceipt, so deterministic verification, complete source coverage,
pending business/compliance approval and zero external actions remain distinct
facts. This does not add a Connector, legal opinion, current-regulation registry
or production outbound engine.

DR-0048 makes that fragment boundary enforceable. A line selected for one known
rule is not treated as fully consumed: every normative sentence fragment must
match one expected semantic pattern, compile to a supported extra-human guard,
or fail closed as unsupported/conflicting. The original line locator remains
the audit anchor. This avoids both whole-line false green and browser-side
keyword inference; it is still a fixed Operations-008 parser rather than a
general policy language.

DR-0049 applies source-derived verification to the fixed Sales-020 adapter. The
server freezes exactly one survey CSV and one rule Markdown, validates the CSV
encoding/schema/value domain and derives cleaning, thresholds, priority,
exclusion and report structure from approved rule locators. Every source row
becomes a decision record with raw and cleaned values, transformations, all
matched profiles, priority application, final label or exclusion and duplicate
link. `customer_segmentation_outcome` is stored on both Artifacts and the
EffectReceipt, so deterministic file verification, a review-required duplicate
assumption, a draft strategy and zero external actions remain distinct facts.
The generated Markdown and CSV are parsed again against a fresh source
derivation. This is not a CRM, customer study, sales-effectiveness verifier or
general clustering engine.

DR-0050 applies the same source-owned boundary to the fixed SRE-010 adapter.
Exactly one allowlisted log is frozen and parsed into observations, source
conflicts, hypotheses and typed action proposals. Observations retain safe line
locators; hypotheses reference supporting and counter evidence; every proposal
is approval-required and unexecuted. Elasticsearch targets remain unresolved
until an SRE supplies an approved non-dedicated-master endpoint. The Markdown
and CSV are independently reparsed against a fresh source derivation, and
`sre_diagnosis_outcome` is persisted on both Artifacts and the EffectReceipt.
This architecture proves an offline review file, not an online monitor,
root-cause oracle, Elasticsearch Connector or durable production change.

DR-0051 applies full-source derivation to the fixed uiux-021 adapter. Exactly
one approved workbook, rule Markdown and page-specification DOCX are frozen.
The service parses every XLSX row rather than the bounded Preview, derives the
severity/frequency/priority ledger and page specs, and preserves duplicate-event,
3% boundary and controlled mapping assumptions. Each group retains the exact
content-addressed source rules and locators used; a boundary group keeps both
frequency sides and no priority rule. Both generated CSVs are independently
reparsed against a fresh source derivation. `ux_prioritization_outcome` is stored
on both Artifacts and the EffectReceipt. This is not user research, online
telemetry, an approved solution, an experiment runner or a production UI writer.

DR-0052 adds a generic narrative-reconciliation step across Artifact Workspace &
Verifier and Governance Control. A passed deterministic Effect is formed before
the Analyst and may supply a compact, content-addressed
`verified_effect_context`. After the normal structure, scope and Anchor checks,
the Runtime compares model claims with the current structured outcome before it
sets `output_used`. Consistent prose may be adopted; partial prose is only an
internal supplement; contradictory or stale prose is rejected from public
Result, Finding, Follow-up, Brief and Commit projections. Verified Artifact bytes
and EffectReceipt remain intact. Snapshot/PostgreSQL persist the sanitized
`narrative_reconciliation` receipt, while raw provider text remains private.
The initial claim extractor is deliberately limited to uiux-021 facts; this is
not a general semantic verifier.

## 7. Eight module maturity

| Module | Current implementation | Missing target work |
| --- | --- | --- |
| Workspace Catalog & Safe Preview | full public folder, 96 refs, bounded previews and integrity checks | enterprise Connector/data policy |
| Task Contract | user instruction, complete workspace scope, loop bounds, Owner/key/version, stable `task_id`, minimal owner-scoped Task record/current pointer, dual Run/Task version checks, parent/child Run lineage and one-Branch recheck scope | production identity, richer carried-fact policy, Task list and cross-tenant policy |
| Planner | strict candidate, autonomous evidence selection, per-round receipt and one bounded repair | retrieval-quality evaluation and richer replanning policy |
| Admission/Policy/Validator | server compilation, deterministic graph/source checks and three-route `TopologyAdmission` | measured benefit/cost policy, production risk admission and direct-tool route |
| Scheduler & Worker Manager | bounded single-loop controller plus explicit waves of at most three in-process read-only Branch Workers, full-DAG WorkUnit projection, dependency readiness, pre-dispatch reservation, partial-result preservation and explicit checkpoint-recovered unit retry | durable leases/queue, recursive or cross-process workers and multi-instance recovery |
| Tool Gateway | twelve fixed local deterministic office adapters with EffectReceipts; no model-owned dispatch | reusable governed tool registry, arbitrary safe commands, Web/SQL/Scheduler/Connector receipts |
| Artifact Workspace & Verifier | independent append-only logical evidence-brief versions, citation membership, server-resolved preview Anchors, branch Evidence Gate, TaskCommit pointer/restore, isolated CSV/Markdown/DOCX/ZIP files and named deterministic validators for twelve fixed capabilities, narrative reconciliation, plus immutable Worker Contribution candidates and anchored adoption/merge | general writable office workspace, reusable semantic/numeric verifier framework, broader narrative claim extraction, conflict-aware edits and multi-host Artifact durability |
| Checkpoint/Event/Governance | ordered events, minimal Task Ledger/current pointer, Task-level CAS, Branch-bound WorkUnit/Contribution ledger, Task/Run lineage, branch/topology/rollback controls, idempotent commands, sanitized receipts, independent records, optional PostgreSQL restart recovery and real single-host PostgreSQL 17.11 Task/WorkUnit transaction gates | distributed WorkUnit queue/lease, multi-instance notification/ownership, in-flight cancellation and policy/approval/Permit integration |

## 8. Security and claim boundary

The current slice can write only new files in an isolated Run Workspace through
twelve fixed server-owned adapters. It never modifies FORTE sources and has no
general shell, Web, SQL, scheduler, email, CRM or external Connector. Fixed code
validators run only service-owned commands in one-use temporary directories and
receive a minimal OS environment allowlist; provider keys, tokens, database DSNs,
`PYTHONPATH` and user shell hooks are not inherited. Plan tool labels remain
intent declarations; only Artifact/Effect receipts prove a fixed adapter ran.
`completed` means a reviewable logical response exists, not that a deterministic
Artifact or external process completed.
The fixed TC-02 test path did not call network or production search, but the
runner does not block direct sockets at the OS boundary. Reports must preserve
that distinction.

See [`DR-0036`](decisions/DR-0036-outcome-first-and-layout-tolerant-evidence.md),
[`SCENARIO-022`](scenarios/SCENARIO-022-verified-outcome-and-audit-location.md),
[`DR-0037`](decisions/DR-0037-tc05-artifact-semantics-and-review-readability.md),
[`SCENARIO-023`](scenarios/SCENARIO-023-understand-finance-artifacts-and-review-evidence.md),
[`DR-0038`](decisions/DR-0038-user-language-source-location-recovery.md),
[`SCENARIO-024`](scenarios/SCENARIO-024-understand-and-recover-missing-table-location.md),
[`DR-0035`](decisions/DR-0035-scenario-effect-gate-and-run-workspace-artifacts.md),
[`SCENARIO-021`](scenarios/SCENARIO-021-verifiable-office-artifact-effect.md),
[`DR-0034`](decisions/DR-0034-one-action-recovery-and-explicit-source-choice.md),
[`SCENARIO-020`](scenarios/SCENARIO-020-retry-or-select-one-source.md),
[`DR-0030`](decisions/DR-0030-actionable-review-and-recoverable-analysis.md),
[`SCENARIO-016`](scenarios/SCENARIO-016-actionable-finding-and-recoverable-analysis.md),
[`DR-0028`](decisions/DR-0028-hierarchical-workspace-and-evidence-review.md),
[`SCENARIO-014`](scenarios/SCENARIO-014-inspect-agent-issue-in-context.md),
[`DR-0029`](decisions/DR-0029-server-verified-evidence-anchors.md),
[`SCENARIO-015`](scenarios/SCENARIO-015-pinpoint-and-compare-agent-evidence.md),
[`DR-0026`](decisions/DR-0026-selective-branch-and-immutable-artifact-history.md),
[`SCENARIO-012`](scenarios/SCENARIO-012-selective-branch-and-artifact-restore.md),
[UI-server fact matrix](contracts/UI_SERVER_FACT_MATRIX.md) and
[current TC-01 Evidence](evidence/DR-0036-TC01-OUTCOME-EVIDENCE-LOCALIZATION-EVIDENCE-20260828.md) and
[current TC-05 Evidence](evidence/DR-0046-TC05-SOURCE-DERIVED-FINANCE-REVIEW-EVIDENCE-20260829.md),
plus [current source-location language Evidence](evidence/DR-0038-USER-LANGUAGE-SOURCE-LOCATION-RECOVERY-EVIDENCE-20260828.md).
