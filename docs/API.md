# Office Agent V0.2 API

明确列出现成待办的纪要可由 `/v1/harness/minutes/split` 返回 `listed_actions=true`、`listed_transcript` 和 `listed_review: [{source_quote, reason}]`。该路径无模型；支持最多 60,000 字的归一化文本，旧拆分仍为 6,000 字。`listed_review` 不计入 `is_multi` 或 `/runs`。见 [DR-0127](decisions/DR-0127-import-listed-meeting-actions.md)。

`LLM_TRUST_ENV` is server configuration, not an API field. Transport failures can be reported as `provider_transport`; `called` still records an attempted call, not a returned result. [Validation evidence](evidence/DEMO1-STOP-TRANSPORT-20261122.md).

No new endpoint or request shape for exact feature extraction. A Run can record `analysis_target_bound` before Analyst. Missing or non-unique feature bindings use existing recovery state and do not produce an adopted finding. [DR-0124](decisions/DR-0124-bind-feature-extract-to-source-cells.md).

For supported agenda tracking tables, one `human_followups[].quotes` array may contain the original decision entry and the entire tracking row. Both are display-only. A table-only response may use `method=rules` without a model request. [DR-0123](decisions/DR-0123-bind-repeated-handoff-to-tracking-row.md).

`POST /v1/harness/minutes/split` optionally returns `deferred_checks: [{topic_quote, source_quote, trigger_quote}]` (default empty). Only `todos` count towards `is_multi`. A split with only deferred checks is successful but non-executable. A recognized but unsupported agenda layout can return 422 in either mode. [DR-0122](decisions/DR-0122-topic-and-trigger-bound-intake.md).

阶段报告中，已知背景段混入明确分工时，纪要拆分返回 422 要求单列；不返回部分待办。不变更请求或回包结构。[场景与范围](decisions/DR-0121-report-outline-before-task-extraction.md)

兼容字段 `topology_admission.dependency_parallelism` 是“无前置单元数减有前置单元数，最低为零”。它不表示依赖图宽度、同时运行人数或委派收益。历史 Snapshot 不重写。[同结构四次回放](evidence/DEMO2-PLAN-LAYERS-20261122.md)。

纪要拆分的人工线索上限为 32，独立于可执行候选上限 8。超出有效人工线索上限时返回 422，不返回部分清单。[复验](evidence/DEMO2-ROLE-NOTES-20261122.md)。

显式计数合交且唯一余项明确另交时，漏掉该独立对应的候选返回 422，即使合交项本身完全有效。唯一余项也可只在人工跟进中独立出现，不会自动生成可执行指令。响应形状不变。[范围及例外](decisions/DR-0116-bind-delivery-units-before-dispatch.md)

人工线索仍只返回原句数组。若服务端发现模型使用非空的旧式人工分组而不能按承诺核清，拆分返回 422，无启动事实。这不是对已有前端响应改名。[依据](evidence/DEMO2-COMMITMENT-UNITS-20261122.md)。

拆分时的合交成员原话用于构造 `instruction`，并通过可选 `todos[].member_quotes` 按原顺序显示在确认页。独立项为空数组，旧响应缺省按无成员处理；不是 /runs 入参。可辨认的合交范围无法核清时，`POST /v1/harness/minutes/split` 返回 422，不把成员当成若干可启动候选。见 [DR-0116](decisions/DR-0116-bind-delivery-units-before-dispatch.md) 与 [DR-0117](decisions/DR-0117-show-bound-members-before-confirmation.md)。

纪要拆分响应的可选扩展 `human_followups: [{quotes: string[]}]` 默认为空。只读候选数和 `is_multi` 仍只计算 `todos`，故 `todos=[]` 可以与非空人工线索共存。人工原话仅供核对，不是 /runs 输入。[DR-0115](decisions/DR-0115-minutes-human-followups-are-not-work-orders.md)。

Demo2 的 TopologyAdmission 可含 `rule_trail: [{code, label}]`；旧记录缺省为空。编号表示当前计划的一次准入或改判，不表示执行回执或收益。见 [DR-0114](decisions/DR-0114-auditable-topology-rule-trail.md)。

公开 workflow 节点增加向后兼容字段 source_coverage（安全文件名 label、status：planned / covered / outstanding）。它是已有分支覆盖记录的投影，不是 Evidence Anchor 或新的 API 操作。[DR-0109](decisions/DR-0109-workflow-source-coverage.md)。

`POST /v1/harness/minutes/split` 的成功结果允许 `todos=[]`、`is_multi=false`。合法空模型输出保持 `method=model`；失败后经规则处理则为 `rules`。该端点不启动 Run。见 [DR-0108](decisions/DR-0108-current-agenda-and-empty-split.md)。

候选的 `candidate_kind` 为 `task` 或 `proposal`，旧响应缺失时按 task 展示。建议不默认采纳；有界的明确准备清单可直接返回 rules，不代表模型已调用。[DR-0112](decisions/DR-0112-distinguish-minutes-proposals-and-meeting-preparation.md)。

明确的末行编号更正随成功响应返回可空的 `correction_quote`；含该标记但不能唯一判定的返回 422。此字段不属于 Run 启动请求。见 [DR-0110](decisions/DR-0110-minutes-final-numbered-correction.md)。

## DR-0103 Workspace Status

`GET /v1/harness/workspace` adds optional `status_read_policy` containing `risk_level` and `autonomy_level` for viewing the public directory counts only. It does not cover file previews or grant action permissions. No new operation or Run; see [DR-0103](decisions/DR-0103-workspace-status-silent-read.md).

## DR-0098 No Protocol Change

Demo3 presets submit only the existing ActionInput through POST /runs. Catalog expected_status, principle IDs and presenter steps are never request fields. Actual state, checks and receipts remain server-owned; no new endpoint or authorization. See [DR-0098](decisions/DR-0098-demo3-ready-boundary-examples.md).

## DR-0097 Plan Strategy and Selected Methods

Plan adds optional `execution_approach={mode:primary|delegate,reason,benefit:none|parallel_depth|context_isolation|review_separation}` and `skill_ids[]` (source_extract/rule_compare/table_reconcile, max3). These are selection facts, not execution/permission receipts. Public reason uses business-text sanitization; procedure bodies remain private. Old records default null/empty. No new endpoint. See [DR-0097](decisions/DR-0097-primary-agent-and-bounded-skills.md).

## DR-0096 Review Origin

No new endpoint or authorization mode. `adaptive_reviews[].origin` is `single_agent | worker_wave`, default worker_wave for old records. Current topology changes from single_controller only in the validated addition commit; initial topology event remains. Eligible single execution has actual Worker/Contribution receipts. New Worker finding IDs are Branch-scoped; persisted old IDs stay unchanged. See [DR-0096](decisions/DR-0096-single-agent-result-driven-delegation.md).

## DR-0093 Follow-up Question Projection

No new fields or operations. For same-task follow-ups (`parent_run_id` and `continuation_reason=执行后续建议`), public `rounds[].question` is the user-facing Snapshot `instruction`, not the private Planner context containing prior goals. `steer_instruction` remains separate. This applies when projecting existing records as well as new runs. Private history is not rewritten. See [DR-0093](decisions/DR-0093-blurt-focused-workbench.md).

## DR-0091 Additive Snapshot And Event Fields

No new endpoint. Snapshot `adaptive_reviews[]` has at most2 records: review_id, status (reviewing/expanded/unchanged/blocked/discarded), after_wave, reason, called, output_used, elapsed_ms, created_at, trigger_finding_ids, added_branch_ids and additions. Each addition contains business title/objective/reason plus approved input refs and parent/trigger IDs. `expanded` means admitted work, not a returned Worker. SSE adds `adaptive_review_started` and `adaptive_review_completed`; both are ordered, versioned server facts. Coordination calls consume the same Run budget before invocation. Invalid proposals preserve existing output and expose blocked review, not silent completion. See [DR-0091](decisions/DR-0091-result-driven-bounded-adaptation.md).

## DR-0090 No Protocol Or Concurrency Change

The new default five-step brief still uses ordinary separate Run requests. Dependency-stage UI reads WorkUnit.depends_on, Branch, Contribution and Worker receipts. No endpoint, difficulty score, forced topology, permission or budget was added. Existing automatic_readonly dispatch remains bounded to three ready Workers per wave. Two live examples yielded3+2, not five simultaneous calls. See [Evidence](evidence/DR-0090-FIVE-WORKERS-20261024.md).


## DR-0089 No Protocol Changes

Six editable examples still submit separate original Run requests under automatic_readonly. Batch summaries use topology_admission, WorkUnit/Worker/Contribution receipts and existing adopted findings. Return to batch issues no mutation; batch membership is browser-local. All version/Owner/idempotency and unknown-start rules remain. No new batch endpoint or difficulty score.

## DR-0088 Responsibility Display

No path, operation, schema or permission change. The UI derives responsibility from existing public Branch, finding, DecisionRequest/Record, uncovered_requirements and next_step facts. `completed` remains Loop completion, not proof that all business questions are resolved. Decision acceptance and same-Task continuation keep their existing version/idempotency controls. No calibrated confidence value is returned. Planner source-type guidance is strengthened, not a new semantic-verification endpoint.

## DR-0087 Follow-Up Continuation

`POST /v1/harness/runs/{run_id}/continue` adds optional `purpose: unfinished_branch | follow_up`, default unfinished_branch.
The default requires branch_id. Follow_up forbids branch_id and requires a nonblank instruction of at least3 characters. Both require idempotency_key, expected_version and expected_task_version. Invalid target combinations return422; stale/active/non-current parents return409; foreign Owner returns404.
Follow_up creates a same-Task child Run, leaves parent immutable, inherits output restrictions, and does not inherit automatic Worker authorization. Exact replay returns the same child. Source scope is replanned; unfinished_branch retains its bounded missing-source scope.
Task GET adds `goal`, and `lineage[].instruction/continuation_reason`. Original route counts remain12 paths/13 operations. This supersedes the earlier independent-Task suggestion contract, not office-action controls. See DR-0087 and Evidence.

## DR-0086 Automatic Readonly Authorization

Existing `POST /v1/harness/runs` accepts optional `execution_policy: manual | automatic_readonly` (default manual).
Automatic requests require `output_preference=analysis_only` and no `action`; invalid combinations return422 before creation.
Run Snapshot/public projection persist the policy; ordinary manual requests omit the default field in the start idempotency digest for compatibility.
The automatic policy authorizes bounded, admitted readonly Worker waves without new per-wave user confirmations. Human decisions, writes and external actions are not authorized. Original `/workers` manual requests still require confirmation.
No new API paths or Batch object. The UI submits three independent Runs, each with its own bounds. Snapshot/Task queries remain the authority; cross-refresh unknown batch-start recovery is not implemented.
See DR-0086 and its Evidence. This supersedes earlier presentation-only notes only for this new explicit policy.

## DR-0085 Presentation Only

No endpoint or public input changed. Presentation space IDs are local UI state, not API workspace IDs or permission grants.
Task grouping uses the existing recent Runs list. Source quotes use EvidenceAnchor; pending choices use the original DecisionRequest/Resolution. Worker dispatch remains explicitly confirmed.
Automatic cross-Task scheduling, import and isolated Demo3 datasets are not added by the new root layout.

## DR-0084 No API Changes

The static showcase makes no API calls. Screenshot capture uses browser-local fixtures for Demo1/2 and existing action endpoints for Demo3 with independent test Owners.
No new routes, scenario selectors, automatic task starts or authority fields. A neutral result fallback reads existing passed statuses only.

## DR-0083 No API Changes

No endpoints or public fields changed. Frontend Worker dispatch requires waiting_input and explicit membership in ready_branch_ids; an empty list no longer falls back to every running Branch.
The existing three-Branch cap, confirmation, expected version, idempotency and Owner rules remain. Saved-version viewing sends no command. See DR-0083 Evidence.

## DR-0082 Presentation Only

Waiting copy and graph disclosure use existing fields and actions. No new route, operation,
permission, model request or server state. Opening details and receipts sends no control command.

## DR-0081 Presentation Only

No API changes. Result navigation, calculation disclosure and execution-record disclosure send
no commands. Branch review, download and controls retain their existing authority and contracts.

## DR-0080 Presentation Only

No protocol, route, authority, version or idempotency changes. Existing Branch, Artifact and
Worker receipt fields drive local disclosure; opening receipts does not dispatch Workers.

## DR-0079 Personal Text Format

ActionInput optionally accepts format_style: spaced | compact. Non-null values are
valid only for format_text; invalid values/other operations fail validation. None or
omission retains the prior spaced behavior and omits the new key on serialization,
preserving legacy request digests and nested Snapshot payload shape. Explicit styles
are included in the versioned input and request digest. No new operation or path.
Preference persistence is browser-local, not authorization. Draft recovery uses the
existing edit_draft command; history is appended, not rolled back or overwritten.

## DR-0078 Local Export Only

No protocol changes. Handoff download is a local Blob from saved office_action
fields and sends no mutation request. UI text describing who should decide is not
an owner assignment, permission or external approval receipt.

## DR-0077 Presentation Only

No route, field or operation changes. Source/draft disclosures and revision change
notices read the existing office_action. Decision notes still cannot dispatch
Workers, edit sources, approve business actions or trigger downstream Runs.

## DR-0076 Presentation Only

No endpoint, field, command or authority change. Local route/file disclosures send no command;
terminal controls omitted in the compact view were already disabled. Worker confirmation is not folded.

## 2026-10-08 Presentation Only

[DR-0074](decisions/DR-0074-execution-detail-disclosure.md) also adds no protocol or control operation;
opening version history is local, while choosing restore still requires the existing versioned rollback request.

[DR-0073](decisions/DR-0073-focused-workspace-disclosure.md) adds no endpoint, public field or permission.
Directory, task-settings and activity-pane disclosure is client-local and sends no control POST.

## 2026-10-07 Integrated Entry, Unchanged Protocol

[DR-0072](decisions/DR-0072-unified-workbench-and-response-ownership.md) adds no endpoint or
permission. The unified blank-task entry chooses ordinary research or the existing explicit `action`
contract. Action controls, Loop decisions and Worker dispatch remain separate operations with their
existing Owner/version/idempotency rules. Client session generation is not a public API field or
server authorization. The count remains twelve paths and thirteen operations; Worker-human recovery
is not added by reusing the action form.

## 2026-09-22 Read-only Source Checks

[DR-0069](decisions/DR-0069-readonly-source-counts-and-reviewable-coverage.md) changes no endpoint or
request. `BenchmarkFilePreview.rows` accepts up to 240 rows; Workspace XLSX preview supplies this bound,
while historical/CSV previews retain their own smaller limits. Existing total_rows/truncated/row_number
and model_input_coverage keep their meanings; raw preview rows may include embedded headers.
`analysis_numeric_rejected` records a single-controller rejection; existing analysis/Worker receipts expose
called/output_used plus safe failure reasons (`source_numeric_conflict` or `source_numeric_contract`).
The private read-only computation context is not an API field, source evidence or a passed EffectReceipt.
No new read-only verification authority, automatic retry or file-generation permission is introduced.

## 2026-09-22 Result Reading

[DR-0068](decisions/DR-0068-result-reading-and-independent-task-acceptance.md) adds no endpoint,
request, response field or permission. Result disclosures are browser-only; top-level DecisionRequest
and existing Artifact/Commit facts remain authoritative. The offline acceptance audit does not write
back into Snapshot or create a new semantic-verification field. Source-location adoption must not be
represented as business correctness; a real read-only run now records a counterexample in Evidence.

## 2026-09-22 Presentation-only Simplification

[DR-0067](decisions/DR-0067-task-first-progressive-disclosure.md) changes no endpoint, request or
response field. Opening result/version views and disclosing examples, work items or receipts are local
browser actions, not Run creation, Worker dispatch or business approval. Existing command/version,
history and evidence-source contracts remain authoritative.

## 2026-09-22 Output Agreement and Reviewed Handoffs

No new path or operation. `POST /runs` adds optional `output_preference`:
`auto` (default), `analysis_only`, or `workspace_files_allowed`. Auto is omitted from serialization to
preserve old request digests. Explicit allow plus a recognized no-file instruction returns 422 before
Run creation/model use. It compiles server `contract.output_policy`; restrictive parent policy still wins.
This permission does not promise a generated file or understand arbitrary natural-language conflicts.

New Runs freeze `contract.collaboration_protocol=reviewed_handoffs_v1`; missing historical values use
`legacy`. Called `worker_runs[]` may add `work_role` (`source_analysis|dependency_review|synthesis_review`),
`repair_count` (0 or 1) and `dependency_assessments[]` with `contribution_id`,
`verdict` (`supported|conflict|insufficient`), `explanation`, `finding_ids`, and located `evidence_anchors`.
Empty legacy fields are omitted. Assessment identity and anchor membership are server validated;
verdict is a model opinion, not semantic verification or a human DecisionRecord.

Structural/location/handoff-structure errors may add one budgeted target-Worker attempt, recorded by
`worker_repair_requested`. Budget, active deadline, control and WorkUnit state are checked before the
new call. Ambiguous anchors, conflicts/insufficient evidence, scope violations and non-structural
provider errors do not auto-retry. Existing versions, idempotency and append-only artifacts remain.
See [DR-0066](decisions/DR-0066-reviewed-handoffs-and-output-agreement.md).

## 2026-09-21 Output and Handoff Receipts

No new path, request field or operation. `contract.output_policy` is server-owned:
`workspace_files_allowed` (legacy default) or `analysis_only`. Only the latter disallows new fixed
run-workspace files; it still permits logical analysis history. Recognition is a bounded set of explicit
no-file phrases, not arbitrary language understanding. A same-Task child inherits a restrictive parent.

`work_units[].input_contribution_ids` records reserved input. `contributions[].input_contribution_ids`
records direct adopted-parent summaries supplied for a called dependent model. They are optional and
omitted when empty, preserving legacy immutable payloads/digests. IDs identify receipts, not evidence
Anchors. The browser cannot submit or edit dependency context. Before a new `/workers` reservation,
stale/unadopted/missing/out-of-scope parent context fails with 409 and no model budget change.
Completed idempotent replay does not revalidate live files or call models; the original payload digest
must still match. `office_output_suppressed` records a skipped adapter, never a successful file write.
See [DR-0065](decisions/DR-0065-output-policy-and-scoped-dependency-handoffs.md).

## 2026-09-20 Additive Receipts

No new path or operation. Round snapshots add optional/default-empty `model_input_coverage[]` entries:
`file_ref`, `unit` (`characters|rows|metadata`), `provided_count`, nullable `total_count`, and `bounded`.
These describe content supplied to models, not understood content. Existing `narrative_reconciliation`
also covers onboarding, finance and release metrics; matching free prose can remain `supplemental`.
Initial adaptive confirmation now has explicit `next_step.ready_branch_ids` before Worker reservation.
Waiting pauses active time; dispatch rejects expired active budgets and pending pause/stop commands.
Worker contribution aggregate anchors permit up to 576 (96 findings x 6), with per-finding limits
unchanged. Planned explicit requirements can bind a unique validated dependent unit, not only a root.
See [DR-0064](decisions/DR-0064-demo12-reliability-and-bounded-narratives.md) for boundaries.

## 2026-09-12 boundary projection clarification

[DR-0063](decisions/DR-0063-integrated-copilot-boundaries-and-swarm-facts.md) adds no path, operation,
control kind or permission. `decision` remains a scoped evidence/decision record; `/workers` remains
explicit bounded read-only dispatch; terminal `/continue` remains separate. Browser boundary notices
do not issue business approvals, risk grades or external-action receipts. Worker calls, contributions,
artifact verification and business gates remain independent facts.

## 2026-09-11 projection clarification

[DR-0061](decisions/DR-0061-reference-aligned-capabilities-and-evidence-choice.md) adds no operation.
The redesigned UI retains start/control/continue/worker/version contracts. Evidence choices bind exact
`resolution_id` and authoritative top-level `decision_request_id/source_revision`; different resolutions
of one Finding are not interchangeable. The existing `stale` request state must not be displayed as
pending. On a terminal Run, `decision(accept)` records a preserved choice, not a child Run; `/continue`
remains a separate explicit action. A missing response is an unknown outcome, not proof of no write.

Base URL: `http://localhost:8010`.

## 1. Public surface

OpenAPI exposes twelve paths and thirteen operations:

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/v1/health` | process health and configured model/storage labels |
| GET | `/v1/harness/workspace` | whole public office folder projection |
| GET | `/v1/harness/workspace/files/{file_ref}` | bounded, integrity-checked file preview |
| POST | `/v1/harness/runs` | start an idempotent Agent Control Loop or an explicit isolated test action |
| GET | `/v1/harness/runs?limit=10` | list recent Owner-scoped Runs for recovery |
| GET | `/v1/harness/runs/{run_id}` | Owner-scoped public Snapshot |
| GET | `/v1/harness/tasks/{task_id}` | Owner-scoped current Task pointer and sanitized Run lineage |
| POST | `/v1/harness/runs/{run_id}/continue` | create a child Run for exactly one unfinished Branch of a terminal Run |
| POST | `/v1/harness/runs/{run_id}/workers` | explicitly confirm and run one admitted read-only Worker wave |
| GET | `/v1/harness/runs/{run_id}/artifacts/{artifact_id}` | Owner-scoped download of one verified Run Workspace file |
| POST | `/v1/harness/runs/{run_id}/controls` | versioned, idempotent pause/resume/steer/stop/rollback |
| POST | `/v1/harness/runs/{run_id}/action-controls` | versioned single-action confirm/revise/defer/cancel/undo |
| GET | `/v1/harness/runs/{run_id}/events?after=N` | ordered named SSE after a sequence |

The former Scenario list/detail/preview routes and legacy
workspace/thread/task/Demo prefixes are not mounted.

`/agent-capabilities` is a browser route only. It composes the existing workspace,
Run, Task and evidence-preview facts and adds no API path. The future Demo 2 smart
work cockpit has no task-queue, priority, route-dispatch or return-to-cockpit
contract in this API and must not be inferred from `topology_admission` alone.

## 2. Owner and persistence

Run and Task endpoints use `X-User-Id`; omission uses `demo_user`. This unsigned header
is a demonstration Owner placeholder, not production authentication. Missing
and wrong-owner Runs both return 404 before the SSE response is created.

There are thirteen operations over twelve OpenAPI paths because `GET` and `POST`
share `/runs`. `STATE_STORE_MODE` accepts `auto`, `memory` or `postgres`.
`auto` uses PostgreSQL when `DATABASE_DSN` is non-empty and otherwise memory;
`memory` explicitly ignores a stale DSN, while `postgres` without a DSN fails
startup. With PostgreSQL selected, accepted Run snapshots, the minimal Task
Ledger, Task continuation receipts, start/control idempotency receipts,
ArtifactVersions and TaskCommits are stored in PostgreSQL; the latter two are
independent append-only rows. Initial start and continuation use one State Store
aggregate commit for the Task/current pointer, Run and idempotency facts. Verified Run
Workspace file metadata remains in the Snapshot, while the bytes live in the
isolated server Artifact store and are rechecked on download. On startup, an
interrupted nonterminal Run is rolled back to completed rounds, receives
`checkpoint_recovered` and pauses; an in-flight provider request is never
automatically replayed. In-flight HTTP requests, asyncio tasks and conditions
remain process-local. In memory mode all Run state disappears on restart. Explicit single-action Runs restore their saved
Snapshot without loop recovery or action replay.

### Single-action test records (DR-0070)

`POST /runs` optionally accepts `action`, with required `operation` and `title`,
and optional `content`, `target`, `due_date` (ISO date), `source_ref` (safe file ref).
Operations are `format_text`, `extract_excerpt`, `create_task`, `send_message`,
`restricted_action`, `compare_materials`. Comparison optionally accepts
`alternative_content` (at most 5000 characters); missing material waits for input.
This field is rejected on other operations. Unknown action fields, including client risk, are rejected.
Absent `action` preserves the ordinary research path. No model is called for actions.

The public Snapshot includes nullable `office_action`: server-owned risk, autonomy,
status, revision, policy version, input, preview, missing fields, required checks,
impact, reversibility, receipt and history. Its `external_action=none`,
`execution_environment=isolated_test_records` and `model_called=false` are explicit.
A receipt is a Snapshot test record, not a verified Artifact or Connector result.

`POST /runs/{run_id}/action-controls` accepts `command`, `expected_version`,
`action_revision`, `idempotency_key`; `revise` requires `replacement` of the same
operation. `confirm` supplies `reviewed_fields`: empty for L3, exactly
`target/content/impact` for L4. Commands are `confirm/revise/defer/cancel/undo/edit_draft/accept_draft/record_decision`.
`edit_draft` requires nonblank `edited_content` (max 5000) and only applies to
extract_excerpt/draft_ready. It increments action revision, preserves source_excerpt
and records content_snapshot on history. `accept_draft` takes no extra field, only for
extract_excerpt/draft_ready, and closes the item as executed so a draft is not left waiting
for a person forever; the source excerpt is untouched and nothing leaves the workspace.
`record_decision` requires selected_option
first/second and nonblank rationale (max 1000), only for complete compare_materials
in awaiting_decision/deferred. It saves decision and a decision_note receipt,
without changing either input or starting a follow-up. Irrelevant fields on other
commands are rejected. Optional decision/history fields permit reading older snapshots;
policy_version v2 records the current policy. This is not a cross-version idempotency
receipt migration guarantee.

Changes invalidate prior review; stale versions return 409, missing/wrong owner
404, invalid input 422. Ordinary `/controls` rejects action Runs. Only executed
personal formatting supports undo. Denied/cancelled actions cannot confirm.

Events are `office_action_prepared`, `office_action_revise`, `office_action_confirm`,
`office_action_defer`, `office_action_cancel`, `office_action_undo`,
`office_action_edit_draft`, `office_action_accept_draft`, `office_action_record_decision`. They use the
existing sequence and Snapshot projection. Action waiting states (including draft_ready) map to Run
`waiting_input`; denied/cancelled to `stopped`; executed/undone/decided to `completed`. Awaiting_decision is a waiting state;
completed for decided means only that the human decision note was stored.
Identical replay returns the original receipt; changed payload with the same key
is rejected. Store failure does not publish the new in-memory state. This is a
single-runtime guarantee, not distributed CAS or real external-effect deduplication.

## 3. Whole workspace

```http
GET /v1/harness/workspace
```

Representative response:

```json
{
  "workspace_id": "forte-public-office",
  "title": "FORTE 公开办公资料库",
  "dataset_version": "345c1ec1487139db9dd319787fa9405ba85d1869",
  "license": "MIT",
  "folder_count": 15,
  "file_count": 96,
  "previewable_file_count": 96,
  "folders": [
    {
      "folder_id": "forte-folder-...",
      "display_label": "财务",
      "availability": "local_input_bundle",
      "file_count": 3,
      "files": [
        {
          "file_ref": "forte-a0bccc1df48cc6a1",
          "display_label": "2025 年上半年往来明细",
          "display_path": "财务/2025 年上半年往来明细.xlsx",
          "extension": ".xlsx",
          "size": 12345,
          "preview_kind": "table",
          "preview_available": true
        }
      ]
    }
  ]
}
```

This projection comes from `public-suite-manifest.json`. It omits benchmark
task instructions, rubric, solution, grading material, source path and digest.
Two task-only external-dependency folders may have zero local input files and
cannot be used to fabricate local data.

`display_path` is a safe business path and may contain nested segments, for
example `算法研发/search_agent_workflow/main.py`. The browser may project these
segments as a folder tree. Expand, search and type-filter state is client-owned;
it does not change the server workspace projection or a Run's whole-workspace
scope. `display_path` is not an operating-system absolute path.

## 4. File preview

```http
GET /v1/harness/workspace/files/forte-a0bccc1df48cc6a1
```

All preview responses include business labels, size, bounded content and:

```json
{
  "security": {
    "integrity_verified": true,
    "read_only": true,
    "active_content_executed": false,
    "external_resources_loaded": false,
    "notes": ["..."]
  }
}
```

Preview kinds:

| Kind | Formats | Bounded output |
| --- | --- | --- |
| `table` | XLSX, CSV | at most 30 columns and 120 rows |
| `document` | DOCX | at most 30,000 extracted characters |
| `pdf` | PDF text layer | page count plus at most 30,000 characters |
| `text` | TXT, Markdown, JSON, logs and code | at most 30,000 characters |
| `unavailable` | encrypted/unsupported/unsafe | safe reason, no guessed content |

Before reading, the Catalog validates relative allowlisted path, declared size,
SHA-256, non-symlink file and archive expansion bounds. It rejects DOCM/macro
content, does not run active content and does not fetch external resources.
Unknown ref is 404; source integrity failure is controlled 503.

## 5. Start a Run

```http
POST /v1/harness/runs
X-User-Id: demo_user
Content-Type: application/json
```

```json
{
  "workspace_id": "forte-public-office",
  "idempotency_key": "harness:client-generated-key",
  "expected_version": 1,
  "instruction": "研究整个资料库，找出值得继续推动的工作，并逐条引用依据。",
  "loop": {
    "max_rounds": 12,
    "max_files_per_round": 16,
    "max_model_calls": 30,
    "deadline_seconds": 7200
  }
}
```

`instruction` is required and contains 3-2,000 characters. The request does not
accept `selected_file_refs`: the server freezes the complete allowlisted input
index and the Planner autonomously selects a bounded evidence set for each
round. Sending a client-owned file scope is rejected as an unknown field.

If the instruction includes one of the supported explicit requirement markers
and a contiguous `1..N` numbered list (`2 <= N <= 12`), the Planner candidate
must account for every item as `planned`, `deferred` or `uncovered`. This is a
bounded syntax, not a general natural-language requirement compiler. The
private coverage table is never returned directly; the public Plan separates
current `units[]`, approved-source `deferred_requirements[]` and no-source
`uncovered_requirements[]`.

`loop` is optional and defaults to the values above. Bounds are 1-24 rounds,
1-24 files per round, 2-60 model calls and 20-14400 seconds. The server freezes
these values plus `scope_mode=whole_workspace` and all stable input refs into
`AgentControlLoopContract`; the browser cannot change the scope or budget while
a Run is active. `deadline_seconds` is an active execution deadline: elapsed
time is frozen during `waiting_input`, explicit pause and terminal states, then
continues from the accumulated active elapsed on a legal resume. It does not
hard-cancel an in-flight provider HTTP request.

The response is `202 Accepted` with `{"run": snapshot, "replayed": false}`.
Reusing the same Owner/key/request returns the original start result with
`replayed=true`. Reusing that key for different content returns 409.

The browser's “新建任务” action adds no API operation. It first creates only a
local blank-draft state and sends no request. The independent server Task exists
only when this endpoint accepts the submitted instruction. Leaving the prior Run
view does not call pause/stop/delete; identical text submitted after another
explicit new-task action uses a new idempotency key, while an unresolved retry of
the same start attempt keeps its original key.

`GET /v1/harness/runs?limit=10` returns `{"runs": [...]}` ordered by the
latest server update. It is Owner-scoped and exists so a browser without local
session state can discover a recoverable nonterminal Run. The client must still
GET the selected Run and reconnect SSE from its authoritative sequence.

The current browser requests `limit=20` for a bounded task-conversation drawer
and groups those returned Snapshots by `task_id`. This is not a Task-list or
unlimited-history contract. Before labeling any opened record current, the
browser calls `GET /v1/harness/tasks/{task_id}` and compares `current_run_id`;
historical Runs are GET-only, while only a confirmed current nonterminal Run may
open `/events?after=last_event_sequence`.

### 5.1 在同一 Task 下继续一条未完成 Branch

```http
POST /v1/harness/runs/{run_id}/continue
X-User-Id: demo_user
Content-Type: application/json
```

```json
{
  "branch_id": "branch-0123456789ab",
  "idempotency_key": "continue-client-generated-key",
  "expected_version": 41,
  "expected_task_version": 3,
  "instruction": "继续核对这条未完成工作线",
  "loop": {
    "max_rounds": 12,
    "max_files_per_round": 16,
    "max_model_calls": 30,
    "deadline_seconds": 7200
  }
}
```

该命令不是恢复旧 Run。旧 Run 必须是 `completed/stopped/failed`，所选 Branch
必须存在且未完成。服务端再次校验 Owner、旧 Run 当前版本、Task 当前版本、Branch 归属、幂等键、
基线 Artifact/Commit 与当前 Workspace revision，然后创建一个 `version=1` 的 child Run。
`expected_version` 保护 parent Run；`expected_task_version` 保护跨 Run 的 current pointer。
任一过期都返回 409，不创建 child，也不更新 Task、Event、Artifact 或 Commit。相同
Owner/key/payload 重试返回同一 child；同 key 不同 payload 返回 409。
child 与父 Run 共享 `task_id`，并记录 `run_sequence`、`parent_run_id`、
`carried_branch_id`、`base_artifact_version`、`base_task_commit`、
`workspace_revision`、`recheck_file_refs` 和 `source_revision_changed`。

child 的权威目标来自旧 Branch objective；请求中的 `instruction` 不能扩大来源范围。
首轮只读取该 Branch 的 `missing_file_refs`，没有缺失列表时使用其批准输入。相同
Owner/key/请求返回同一个 child 且 `replayed=true`；旧版本、完成 Branch、错 Owner
或同 key 不同内容返回冲突/未找到。父 Snapshot、Event、ArtifactVersion 与 TaskCommit
保持不变。

### 5.2 查询 Task 当前 Run 与历史

```http
GET /v1/harness/tasks/{task_id}
X-User-Id: demo_user
```

代表性响应：

```json
{
  "task_id": "task-0123456789ab",
  "task_version": 4,
  "current_run_id": "harness:...",
  "run_sequence": 4,
  "parent_run_id": "harness:...",
  "workspace_revision": "345c1ec1487139db9dd319787fa9405ba85d1869",
  "status": "completed",
  "current_artifact_id": "artifact-...",
  "current_artifact_version": 2,
  "current_commit_id": "commit-...",
  "lineage": [
    {
      "run_id": "harness:...",
      "run_sequence": 1,
      "parent_run_id": null,
      "status": "stopped",
      "created_at": "2026-08-31T02:00:00Z",
      "updated_at": "2026-08-31T02:05:00Z"
    }
  ],
  "lineage_total": 4,
  "lineage_truncated": false
}
```

Task record 只持有需要 CAS 的最小 current pointer；`status`、当前 Artifact/Commit 和
lineage 来自它指向的 Run 记录，不在 Task 表复制。响应最多返回最近 100 条 lineage，
`lineage_total/lineage_truncated` 明确是否省略更早记录。错误 Owner 与不存在 Task 使用
相同 404。Task record 缺失但 Run 存在、current Run 缺失或 current 身份/版本不一致时
返回 503，不合成 `unknown` 或按更新时间猜选。GET 不做临时 backfill；旧数据只在
Runtime setup 时通过连续 sequence、无 parent 的根 Run 和完整 parent 链保守迁移，链路
损坏会在 setup 阶段 fail closed。

### 5.3 确认并执行一批受限只读 Worker

```http
POST /v1/harness/runs/{run_id}/workers
X-User-Id: demo_user
Content-Type: application/json
```

```json
{
  "branch_ids": ["branch-0123456789ab", "branch-fedcba987654"],
  "idempotency_key": "workers-client-generated-key",
  "expected_version": 18,
  "confirmed": true
}
```

只有当前 Snapshot 的 `topology_admission.mode=adaptive_readonly_workers`、Run 非终态、
用户明确 `confirmed=true` 且 Branch 为服务端 ready 时才可派发。`branch_ids` 可省略；
此时服务端使用最新 `ready_branch_ids`，每批最多三个。每个 Worker 只获得自己的
Branch objective 和批准 `input_file_refs`。模型调用预算在派发前进入版本化 Snapshot；
预算不足、依赖未完成、重复 Branch、旧版本或越界来源全部拒绝，且不会部分派发。
`ready_branch_ids=[]` 时前台不得提供 Worker 动作；普通
`candidate_branch_ids` 或显式延后 Branch 只能走单 Branch control resume。

Worker 返回不等于采用。Runtime 记录兼容投影 `worker_runs[]`，同时把完整 Branch DAG
一对一投影为独立 `work_units[]`，并把每次返回追加为不可变 `contributions[]`。WorkUnit
只记录执行状态、attempt、依赖、批准来源与候选指针；Branch 继续拥有业务目标和
Evidence Gate。服务端按来源范围、Evidence Anchor、Branch 与适用 narrative
reconciliation 形成 `adopted/ambiguous/rejected/failed`。
只有 adopted findings 进入新的普通 `artifact_versions[]` 和 `commits[]`；
`shared_artifacts[]` 保存本批 adopted/waiting/failed 回执。一个失败 Branch 不清空其他
已采用贡献。相同幂等键和相同 payload 只回放原 reservation；相同键配变化 payload
冲突。模型调用前必须先持久化 `reserved` WorkUnit、预算和
`worker_wave_reserved`。返回后依次投影 `work_unit_started`、
`contribution_recorded`、采用/等待/失败和 `worker_wave_committed`。

PostgreSQL 重启保留 validated Branch DAG、TopologyAdmission、已完成 Contribution 和
ArtifactVersion；未确认返回的在途 WorkUnit 变为
`checkpoint_recovered_in_flight_worker`，绝不自动重放。只有新的幂等键、当前 Run
version 和原 Branch 批准来源可以显式重试该目标单元。公共 WorkUnit 不含 Owner、
reservation id 或内部 error；公共 Contribution 不含 raw Run/Catalog revision。当前实现
是单 API 进程内的有界 Analyst Worker 台账，不是队列、lease 或分布式 Worker Runtime。

## 6. Public Snapshot

Important fields:

`owner_id` is private authorization state and is never part of this public
model, Run GET, Run list or SSE JSON. WorkUnit/Contribution public projections
also remove reservation identifiers and raw source revisions.

```json
{
  "run_id": "harness:...",
  "task_id": "task-0123456789ab",
  "task_version": 2,
  "run_sequence": 2,
  "parent_run_id": "harness:...",
  "continuation_reason": "继续未完成任务",
  "carried_branch_id": "branch-0123456789ab",
  "base_artifact_version": 1,
  "base_task_commit": "commit-0123456789ab",
  "workspace_revision": "345c1ec1487139db9dd319787fa9405ba85d1869",
  "recheck_file_refs": ["forte-..."],
  "source_revision_changed": false,
  "workspace_id": "forte-public-office",
  "status": "completed",
  "version": 22,
  "last_event_sequence": 21,
  "instruction": "...",
  "instruction_source": "user",
  "source_documents": [
    {"file_ref": "forte-...", "display_label": "...", "display_group": "..."}
  ],
  "contract": {
    "contract_version": "agent-control-loop.v1",
    "goal": "...",
    "scope_mode": "whole_workspace",
    "allowed_file_refs": ["forte-...", "... all 96 stable refs ..."],
    "max_rounds": 12,
    "max_files_per_round": 16,
    "max_model_calls": 30,
    "deadline_seconds": 7200,
    "external_action": "none"
  },
  "budget": {
    "rounds_used": 2,
    "files_verified": 8,
    "model_calls_used": 5,
    "elapsed_ms": 71461,
    "stop_reason": null
  },
  "rounds": [],
  "branches": [
    {
      "branch_id": "branch-...",
      "unit_id": "verify-revenue",
      "round_number": 1,
      "parent_branch_id": null,
      "title": "核对收入证据",
      "depends_on": [],
      "input_file_refs": ["forte-..."],
      "verified_file_refs": ["forte-..."],
      "missing_file_refs": [],
      "status": "completed",
      "requires_human_gate": false
    }
  ],
  "active_branch_id": null,
  "control_state": "running",
  "control_events": [],
  "decision_requests": [],
  "decision_records": [],
  "topology_admission": {
    "mode": "fixed_workflow",
    "work_unit_breadth": 3,
    "independent_branch_count": 3,
    "source_span": 3,
    "remaining_model_calls": 27,
    "remaining_time_seconds": 7190,
    "external_action": "none",
    "reasons": ["多个独立工作包来自同一目录/职能，先用固定流程避免把同源拆成伪并行。"],
    "user_confirmation_required": false
  },
  "worker_runs": [],
  "work_units": [
    {
      "work_unit_id": "branch-0123456789ab",
      "branch_id": "branch-0123456789ab",
      "unit_id": "verify-revenue",
      "depends_on": [],
      "approved_file_refs": ["forte-..."],
      "state": "adopted",
      "attempt": 1,
      "version": 6,
      "latest_contribution_id": "contribution-0123456789ab",
      "status_reason": null
    }
  ],
  "contributions": [
    {
      "contribution_id": "contribution-0123456789ab",
      "work_unit_id": "branch-0123456789ab",
      "branch_id": "branch-0123456789ab",
      "attempt": 1,
      "worker_run_id": "worker-0123456789ab",
      "approved_file_refs": ["forte-..."],
      "evidence_anchors": [],
      "gate_status": "adopted",
      "gate_reason": "服务端来源、定位与分支证据门通过",
      "artifact_version": 1,
      "summary": "已形成一份候选并进入阶段成果"
    }
  ],
  "shared_artifacts": [],
  "workspace_artifacts": [
    {
      "artifact_id": "workspace-artifact-0123456789ab",
      "capability_id": "office-finance-reconciliation",
      "scenario_id": "TC-05",
      "title": "2026 期末未付明细",
      "file_name": "未付统计.csv",
      "media_type": "text/csv",
      "size": 4821,
      "version": 1,
      "round_number": 1,
      "source_file_refs": ["forte-..."],
      "validator_id": "validator-finance-reconciliation-v2",
      "verifier_status": "passed",
      "checks": [
        {"check_id": "check-finance-unpaid-rows", "label": "来源行、方向与定位逐字段复算", "passed": true, "detail": "31 条来源行与批准工作簿一致"}
      ],
      "summary": "31 条记录已逐行复算。",
      "covered_period": "2026 年期末",
      "statistic_basis": "筛选期末余额大于 0 且方向为‘贷’的行；每行代表一个科目与客商组合。",
      "purpose": "查看 2026 年期末待付款项；不是三期合并表。",
      "record_count": 31,
      "deliverable_type": null,
      "key_outputs": [],
      "key_outputs_label": null,
      "review_guidance": null,
      "execution_summary": null,
      "self_test": null,
      "finance_review_outcome": {
        "outcome_id": "finance-review-outcome-finance-018",
        "status": "review_required",
        "decision": "当前启发式未发现跨期风险候选，仍需财务复核；未执行付款、核销、记账或坏账确认。",
        "summary": "2026 期末未付 31 条、未收 2 条；三期启发式候选 0 条。",
        "period_ids": ["2025_h1", "2025_h2", "2026"],
        "unpaid_count": 31,
        "unpaid_total": "3984606.46",
        "unreceived_count": 2,
        "unreceived_total": "4992891.47",
        "candidate_count": 0,
        "candidates": [],
        "method": "同一科目+客商在三个期间均为正数借方期末余额且金额完全相同，才列为候选。",
        "limitations": ["未检查期间内发生额、账龄、币种、主体、核销记录或贷方余额。"],
        "human_review_required": true,
        "original_inputs_modified": false,
        "external_action": "none"
      },
      "download_path": "/v1/harness/runs/harness:.../artifacts/workspace-artifact-0123456789ab",
      "original_inputs_modified": false,
      "review_required": true,
      "external_action": "none"
    }
  ],
  "effect_receipts": [
    {
      "receipt_id": "effect-receipt-0123456789ab",
      "capability_id": "office-finance-reconciliation",
      "scenario_id": "TC-05",
      "status": "passed",
      "state": "冻结三个只读工作簿",
      "action": "在隔离 Run Workspace 生成核对表并复算",
      "observation": "三个 Artifact 的确定性检查通过",
      "cost": "本地确定性处理；没有外部调用",
      "result": "工件可下载，原始输入未修改",
      "artifact_ids": ["workspace-artifact-0123456789ab"],
      "finance_review_outcome": {
        "outcome_id": "finance-review-outcome-finance-018",
        "status": "review_required",
        "decision": "当前启发式未发现跨期风险候选，仍需财务复核；未执行付款、核销、记账或坏账确认。",
        "summary": "2026 期末未付 31 条、未收 2 条；三期启发式候选 0 条。",
        "period_ids": ["2025_h1", "2025_h2", "2026"],
        "unpaid_count": 31,
        "unpaid_total": "3984606.46",
        "unreceived_count": 2,
        "unreceived_total": "4992891.47",
        "candidate_count": 0,
        "candidates": [],
        "method": "同一科目+客商在三个期间均为正数借方期末余额且金额完全相同，才列为候选。",
        "limitations": ["未检查期间内发生额、账龄、币种、主体、核销记录或贷方余额。"],
        "human_review_required": true,
        "original_inputs_modified": false,
        "external_action": "none"
      },
      "external_action": "none"
    }
  ],
  "artifact_versions": [
    {
      "artifact_id": "artifact-...",
      "version": 1,
      "status": "verified",
      "kind": "evidence_brief",
      "round_number": 1,
      "summary": "...",
      "findings": [],
      "follow_ups": [],
      "evidence_gaps": [],
      "source_file_refs": ["forte-..."],
      "review_required": true,
      "external_action": "none"
    }
  ],
  "commits": [
    {
      "commit_id": "commit-...",
      "artifact_id": "artifact-...",
      "artifact_version": 1,
      "operation": "commit",
      "parent_commit_id": null,
      "external_action": "none"
    }
  ],
  "last_commit": {
    "commit_id": "commit-...",
    "artifact_version": 1,
    "operation": "commit",
    "external_action": "none"
  },
  "brief": {
    "outcome": "completed",
    "rounds_completed": 2,
    "external_action": "none"
  },
  "plan": {
    "summary": "...",
    "selection_reason": "为什么本轮选择这些文件",
    "units": [],
    "deferred_requirements": [
      {
        "title": "搜索 Agent 运行可靠性",
        "objective": "核对运行可靠性并给出来源。",
        "reason": "已有批准来源，但本轮文件预算未能完整纳入。",
        "candidate_file_refs": ["forte-..."]
      }
    ],
    "uncovered_requirements": []
  },
  "model_receipt": {
    "called": true,
    "model": "deepseek-v4-pro",
    "elapsed_ms": 14685,
    "output_used": true
  },
  "analysis_receipt": {
    "called": true,
    "model": "deepseek-v4-pro",
    "elapsed_ms": 18041,
    "output_used": true
  },
  "result": {
    "summary": "...",
    "findings": [
      {
        "title": "...",
        "detail": "...",
        "fact_summary": "发生了什么",
        "impact": "不处理会影响什么",
        "file_refs": ["forte-..."],
        "evidence_anchors": [
          {
            "file_ref": "forte-...",
            "role": "observed",
            "label": "实际运行记录",
            "locator_kind": "text_lines",
            "start": 42,
            "end": 45,
            "excerpt": "...server-copied bounded source text..."
          }
        ],
        "review": {
          "requires_human_decision": true,
          "question": "需要按哪一种口径继续？",
          "why_human": "两个业务来源冲突，服务端不能替用户选择权威口径。",
          "options": [
            {
              "option_id": "A",
              "label": "先核对版本",
              "meaning": "先确认测试使用的代码版本。",
              "agent_next_step": "只读核对版本与时间记录。",
              "next_instruction": "核对测试记录与发布记录是否属于同一代码版本。",
              "affected_branch_ids": ["branch-0123456789ab"],
              "required_file_refs": ["forte-0123456789abcdef"],
              "estimated_additional_rounds": 1,
              "external_action": "none"
            },
            {
              "option_id": "B",
              "label": "先形成修复建议",
              "meaning": "按现有设计基线形成只读修改建议。",
              "agent_next_step": "输出待修改位置和验证清单。",
              "next_instruction": "基于当前设计基线形成只读修复建议和验证清单。",
              "affected_branch_ids": ["branch-0123456789ab"],
              "required_file_refs": ["forte-0123456789abcdef"],
              "estimated_additional_rounds": 1,
              "external_action": "none"
            }
          ],
          "recommended_option_id": "A",
          "recommendation_reason": "先消除版本差异可避免错误归因。",
          "after_confirmation": "创建新的只读 Control Loop 继续核对。"
        }
      }
    ],
    "follow_ups": ["由用户确认后可作为新 Run 启动的下一步任务"],
    "review_required": true
  },
  "validation_errors": []
}
```

`deliverable_type`, `key_outputs`, `key_outputs_label`, `review_guidance`,
`execution_summary` and `self_test` are
optional fixed-adapter facts. TC-10 uses them to identify a flow-design DOCX,
list its six terminal states, explain why business/compliance review remains,
and state that dialing, CRM writes and SMS did not occur. The browser must not
infer those facts from a file name or model prose; EffectReceipt
`prohibited_side_effects[]` and `external_action=none` remain the action receipt.
TC-02 uses `key_outputs_label="文件变更"` and `self_test` to publish its original
instruction, expected archive members, two local commands, expected checks and
failure signals. `self_test` is a review contract, not proof that the browser or
user ran those commands; the Artifact checks and downloaded ZIP content gate own
the actual execution fact. TC-02 `key_outputs[]/execution_summary` also project
the policy boundary: the default policy deterministically executes planned tools
behind a replaceable `action_policy`, while outer Planner/Analyst receipts do not
prove model-driven action selection inside the downloaded project.

TC-10 additionally publishes optional `outbound_flow_outcome` on its Artifact
and EffectReceipt. It contains `status=approval_required|invalid`, dynamic source
rule/coverage counts, nodes, edges, guards, terminals, graph-integrity facts,
parsed parameters, human-approval and no-action boundaries. `rules[]` exposes
safe `locator/excerpt` values and mapped public IDs; it never exposes source
bytes, absolute paths, internal hashes or validator implementation. The browser
must not infer these facts from the DOCX filename or model prose. A passed
Artifact means the fixed source, generated DOCX and graph structure were
recomputed successfully, not that a compliance approval or external action
occurred.

TC-13 additionally publishes optional `customer_segmentation_outcome` on both
Artifacts and the EffectReceipt. It contains `status=sales_review_required`,
dynamic source/unique/duplicate/classified/unclassified/excluded and per-profile
counts, source-derived cleaning parameters and rules, one decision per original
CSV row, `duplicate_policy_assumption=exact_non_id_payload`,
`policy_assumption_review_required=true`, `priority_witness_count`,
`strategy_evidence_status=no_approved_strategy_source`, the pending sales
decision and `external_action=none`. Clients must not infer counts from current
sample IDs, treat a zero witness as proof that priority was exercised, promote a
draft template into an approved strategy, or interpret a passed Artifact as a
CRM/customer action.

TC-14 additionally publishes optional `sre_diagnosis_outcome` on both Artifacts
and the EffectReceipt. It contains `status=incident_review_required|invalid`,
dynamic source-line/cluster/index/node/metric facts, observations, source
conflicts, evidence-bound hypotheses, typed action proposals, business
mitigations, `resolved_target_count=0`, the pending SRE decision,
`original_inputs_modified=false` and `external_action=none`. Public proposal
commands contain only placeholders and are never execution receipts. Clients
must not infer causality from co-occurrence, select a dedicated master as an
endpoint, or interpret a passed Artifact as approval or execution.

TC-15 additionally publishes optional `ux_prioritization_outcome` on both
Artifacts and the EffectReceipt. It contains
`status=prioritization_review_required|invalid`, complete row coverage,
included/excluded/manual-review decisions, dynamic group and P0-P4 counts,
duplicate-event facts, parsed rules/specs, controlled mapping assumptions,
3% source conflicts, and per-group `rule_refs[]`. Rule IDs bind a semantic slot
to approved excerpt/parameters; refs also carry readable source locators. A
disputed boundary group keeps two frequency refs and no priority ref. Clients
must not compute from bounded Preview rows, treat adapter mappings as source
facts, promote `no_approved_solution_source` templates into approved fixes, or
interpret a passed Artifact as user research, experience improvement or a
production action.

Effect-backed rounds may additionally publish `narrative_reconciliation` on the
Round and current Snapshot. Its public fields are `status`, `authority`,
`model_disposition`, opaque `outcome_revision`, `effect_receipt_id`,
`model_returned`, `comparable_claim_count`, sanitized `conflicts[]`, `message`
and `checked_at`. Status is `consistent|partial|contradictory|stale|not_applicable`;
authority is `deterministic_outcome|model_only`; disposition is
`adopted|supplemental|rejected`. A conflict contains a stable ID, kind, public
narrative/outcome paths, a short sanitized excerpt, expected/observed values and
severity. Raw provider responses, prompts, CoT and private audit drafts are not
part of the public API.

`called=true` means the Analyst returned. `output_used=true` additionally
requires `model_disposition=adopted`. A contradictory, stale or partial model
response cannot populate public `result`, Findings, Follow-ups, the round Result,
Brief or Commit; a passed deterministic Artifact and EffectReceipt remain valid.
The initial deterministic claim comparison is implemented for the TC-15
`ux_prioritization_outcome`; other tasks without an admitted structured outcome
remain `model_only/review_required` rather than being labeled verified.

`source_documents` and `contract.allowed_file_refs` are the full safe workspace
index. They are not the files read by the Analyst. The authoritative per-round
evidence scope is `rounds[].input_file_refs`, and the public reason is
`rounds[].plan.selection_reason`. The server compiler caps the union of those
refs at `max_files_per_round` before any file content reaches the Analyst.
For an explicit numbered requirement contract, a whole root unit removed by
that cap becomes a public deferred requirement with a waiting Branch rather
than disappearing. Internal `requirement_coverage` and
`planner_search_hint` remain private Planner/compiler data.

`branches[]` is the server-owned projection of validated plan units. Branch
identity, dependency, verified/missing refs and status are not model-owned UI
interpretations. `rounds[].branch_ids` connects a round to its Branch records;
`active_branch_id` identifies the branch selected for a resumed evidence round.

`result.follow_ups` contains at most four model-proposed next tasks. It is not a
server-side acceptance record. The current browser starts a separate Run only
after the user confirms one proposal. There is no per-follow-up citation field
in the current contract. A review UI may show the current result's Finding refs
as explicitly labeled context, but must not present them as direct evidence for
an individual proposal.

The issue-review page reuses the Preview endpoint. Finding review uses its own
`file_refs` and server-resolved `evidence_anchors`; Gap/Branch review uses
`candidate_file_refs` or `missing_file_refs`. Opening or selecting an Anchor is
client-only. Closing a pending human-decision sheet is different: the browser
records `command=decision`, `decision_action=defer` before closing, so omission
is not confused with rejection and the versioned receipt survives reconnect.

The Analyst supplies verbatim quote candidates, not trusted line numbers. The
server resolves each accepted candidate against the exact bounded table/text
projection used in that round, requires a unique row or text match, removes the
raw candidate and publishes only `evidence_anchors`. `text_lines` refers to
safe extracted preview lines; for PDF/DOCX it is not an original page or native
paragraph coordinate. `table_rows` is row-level, not cell-level semantic proof.
Each newly adopted Finding needs at least one resolved Anchor. Anchor membership
and location do not prove entailment, arithmetic, completeness or correctness.
Text resolution first uses strict whitespace-normalized matching. If that yields
no candidate and the normalized quote has at least 12 characters, the server may
ignore safe-Preview layout whitespace and punctuation while retaining its line
map. Exactly one position becomes `exact`; repeated positions remain `ambiguous`.
This is not fuzzy or semantic matching.
If the first Analyst candidate cannot be uniquely located, the Runtime may spend
one additional Analyst call inside the same Run budget. It emits
`analysis_validation_rejected` before retrying and never publishes rejected
content. Each quote receives a server-owned EvidenceResolution: `exact` means one
bounded Preview location, `ambiguous` means multiple candidates and `unavailable`
means none. A source revision change emits `stale`; a candidate that fails the
server's current-source recomputation emits `rejected`. A second attempt may retain only uniquely anchored
Findings and emit `analysis_partial_adopted` plus `partial_artifact_saved`. The
unresolved Finding and candidates remain in `next_step.evidence_resolutions`; only
their affected Branches wait. If no Finding can be adopted, the round is still
preserved with `recovery_kind=source_location`. Repeated schema failures use
`analysis_output`. Scope or integrity violations still fail closed.

The production Analyst call has its own configurable timeout, default 180
seconds, and requests at most 12,000 output tokens. Its strict draft schema does
not accept server-owned IDs, Branch bindings, anchors or resolutions. The prompt
asks for at most two candidate Findings per root unit and one per dependent
unit, with a prompt-level maximum of 24; the public/server result contract still
allows 96 and accepted Findings are never silently truncated. Length exhaustion,
invalid JSON, schema mismatch and Provider timeout/response errors emit
`analysis_structure_rejected` with a classified `failure_kind`; Branch binding
and source-location failures use `analysis_validation_rejected`. Both paths
allow at most one bounded repair.

After resolution, the Runtime may omit a Finding when every verified `observed`
month/day lies outside an explicit Chinese date window in the original instruction;
it emits `analysis_scope_filtered`. A model-proposed human review without an exact
`contradiction` Anchor is removed with `decision_gate_suppressed`. These rules do
not authorize an out-of-scope ref and do not implement a general predicate compiler.

`review.options[]` is model-proposed handling context, not a server decision or
approval. Every option projects `affected_branch_ids`, `required_file_refs`,
`estimated_additional_rounds` and `external_action=none`. The browser first posts
a versioned and idempotent `decision` command bound to the Finding/Resolution and
Branch. `accept`, `decline` and `defer` become `decision_records[]`; they do not
alter source files or perform an external action. Accepting a business option then
combines its `next_instruction`, label and optional feedback in a new independent
Run. Accepting an ambiguous source candidate instead records the candidate, steers
the current Run and resumes only the affected waiting Branch.

`recovery_kind` does not imply that every Run is resumable. When the same
recoverable gap reaches `status=stopped` with `next_step.decision=budget_exhausted`,
the old Run is terminal and must not receive `resume` or `steer`. The client may
use one ID from `candidate_branch_ids` and POST `/runs/{run_id}/continue`. Prior
Branches, receipts and ArtifactVersions remain on the old Snapshot; the child Run
keeps the same `task_id`, uses the matching Branch objective as authority and
rechecks exactly that Branch's missing/approved refs. Optional user direction
cannot widen the service-owned source scope.

For a nonterminal Gap, the client derives its recovery sheet only from the latest
Snapshot: `next_step.recovery_kind`, the bound Branch objective/status and refs,
Gap candidates, plus Planner/Analyst `called/output_used` receipts. A missing
Anchor means the server has no unique source position; it is not permission for
the browser to invent a row or ask the user to edit the candidate file. Feedback
is optional. A waiting Branch may be resumed directly; if feedback is supplied,
the client records a versioned steer before the versioned Branch resume.

The API does not add a separate “retry modal” state. The browser derives the
interaction from the same Snapshot facts: non-ambiguous recoverable Branches show
one recommended resume and keep optional feedback/audit detail collapsed;
`EvidenceResolution(status=ambiguous)` shows the candidate count and requires an
explicit selection before `decision_action=accept` can be submitted. No request is
sent and no next-round budget is consumed merely by opening either surface.

Current statuses are `queued`, `indexing`, `planning`, `validating`,
`analyzing`, `verifying`, `waiting_input`, `paused`, `completed`, `stopped`
and `failed`;
compatibility `ready_to_execute` is retained for runtimes built without an
Analyst.

`decision_records[]` is append-only Snapshot state. Each record carries a stable
Decision ID, `action`, Finding/Resolution/Branch binding, selected option or
candidate when applicable, optional user feedback, accepted task version and
`external_action=none`. It is the reconciliation fact after reconnect; a toast or
button animation is not a decision receipt.

Open `decision_requests[]` are authoritative at the Run Snapshot top level.
Any round-level copy is a compatibility projection and may be absent. Clients
must bind decisions with the packet's Finding, Resolution, Branch, public source
revision and current expected version. Closing a UI may happen before a best-effort
`defer`; a failed control response does not change packet state and must not be
presented as a DecisionRecord.

The current PostgreSQL adapter persists these records only as part of the Run
Snapshot JSONB. Runtime validation enforces current source revision and candidate
recomputation, but the database has no independent DecisionRecord/EvidenceResolution
table, source-revision foreign-key constraint or multi-instance CAS. The DR-0032
restart gate verifies sequential Runtime recovery of one pending decision; it is
not a claim that an interrupted provider call or concurrent writer is durable.

`workspace_artifacts[]` and `effect_receipts[]` are separate from the model's
logical evidence brief. An effect receipt records
`state -> action -> observation -> cost -> result`; an Artifact record names the
server-owned validator and its checks. Only `verifier_status=passed`, verified
bytes and a successful Owner-scoped download prove that the fixed local adapter
created a real Run Workspace file. They do not prove arbitrary instructions are
implemented, and they never authorize a source-file or external-system mutation.
For one Artifact, `source_file_refs` identifies content sources. Optional
`covered_period/statistic_basis/purpose/record_count` are service-owned display
facts. The EffectReceipt may cite a wider fixed-adapter task context; clients
must not infer an Artifact's period or row semantics from source count.
Artifact `checks[]` remain attached to each downloadable file. Run-level check
totals and `deterministic_verification_completed.details.check_count` count
unique `check_id` values; `passed_check_count` is conservative across repeated
projections. If two files share the same twelve IDs, the EffectReceipt and UI
must say that two deliverables share twelve checks, not report twenty-four
independent checks.

Optional `business_gate_outcome` is a service-owned business decision projection
shared by the Artifacts and EffectReceipt. It contains `status`, `decision`,
formal `gates[]`, `auxiliary_metrics[]` and a bounded `records[]` ledger. Every
formal Gate retains numerator, denominator, operator, threshold, actual value,
pass/fail state and source rule. Clients must render this independently from
`verifier_status`: a valid DOCX/CSV may pass deterministic checks while the
source-derived release conditions fail. The browser must not recompute the
decision, promote auxiliary metrics into formal Gates or let a green Artifact
hide a non-green business outcome.

Optional `legal_review_outcome` is the source-derived projection for the fixed
Legal-020 adapter. It contains document/rule coverage, dynamic risk and missing-
material counts, signing-evidence count and six `documents[]`; each document has
21 assessments with `triggered/not_triggered/unverifiable`, rule level, approved
`source_file_ref`, source locator/excerpt, fact, judgment, reason, owner,
remediation and exit condition. Clients must not turn `not_triggered` into legal
approval or `unverifiable` into pass/fail. In particular, a lawyer license number
without a Registry/Connector receipt remains `unverifiable`, and a package
signature object would still not prove authenticity or authorization effect.

Optional `candidate_review_outcome` is the source-derived projection for the
fixed hr-001 adapter. It contains the dynamic role/candidate/assessment counts
and ten `reviews[]`; every review carries one role JD ref, one resume ref, a
human-review-only recommendation and bounded `assessments[]`. Each assessment
contains `condition_type`, `met/not_met/unverifiable/human_exception_required`,
both approved source refs, both safe locators/excerpts, fact, judgment, reason,
owner, interview-or-evidence action and exit condition. Clients must not infer
`not_met` from an omitted resume fact, treat an explicit JD exception as an
automatic waiver, or turn any recommendation into hiring/rejection. The same
outcome is stored on all three TC-06 Artifacts and the EffectReceipt so it can be
restored from the authoritative Snapshot; it is not a separate ATS decision
ledger.

For code artifacts, optional `self_test.test_suites[]` is a public projection of
the server-owned test manifest. Each suite has `suite_id`, Chinese `label`,
`test_files`, `test_count` and public `test_ids`. Optional
`test_manifest_file` names the downloadable manifest and
`test_manifest_matches_collected=true` means the server compared those IDs with
the actual collected set. Clients must reject a suite whose count and ID length
differ, and must not infer test names from prose. Artifact and EffectReceipt
`source_file_refs` each allow at most 96 entries so a complete Workspace-backed
artifact is not silently truncated; ordinary clients still receive only approved
opaque `file_ref` values, never internal paths or digests.

`artifact_versions` and `commits` are safe Snapshot projections of independent
append-only Store records. ArtifactVersion contains the complete logical
read-only brief for one completed round; it remains `draft` or `verified` and is
not mutated to represent submission. TaskCommit separately selects the current
version. `operation=rollback` means the current brief pointer was restored to a
historical version by creating another Commit. None of these facts means an
original office file or external system changed.

`completed` means the Evidence Gate found no unresolved citation gap in the
selected evidence and the read-only results passed schema, selected-citation,
evidence-location and boundary checks. It does not mean the answer is
semantically correct or a plan-declared tool executed. Conversely, a verified
Run Workspace Artifact can survive a later Analyst rejection or waiting state;
the UI must show model adoption, Loop state and deterministic effect as three
different facts.

## 7. Download a verified Run Workspace Artifact

```http
GET /v1/harness/runs/{run_id}/artifacts/{artifact_id}
X-User-Id: demo_user
```

The route accepts only an Artifact ID already bound to the same Owner and Run.
Before returning bytes it verifies the stored record, file size and private
digest. Success uses the recorded media type, `Content-Disposition: attachment`,
`X-Content-Type-Options: nosniff` and `Cache-Control: private, no-store`.
Unknown Owner/Run/Artifact returns 404; missing or drifted bytes fail closed with
503. The public Snapshot and DOM never expose the private digest or storage path.

## 8. Control a Run

```http
POST /v1/harness/runs/{run_id}/controls
X-User-Id: demo_user
Content-Type: application/json

{
  "command": "steer",
  "instruction": "下一轮优先核对付款条件",
  "expected_version": 12,
  "idempotency_key": "control-client-generated-key"
}
```

Commands are `pause`, `resume`, `steer`, `stop`, `rollback`, `decision` and
`topology_override`.
`steer` requires an instruction and applies only to the next round. Pause and
stop are accepted immediately but applied only at a safe point between model
calls. A stale version, illegal transition or same key with different content
returns 409. An identical replay returns the first control result with
`replayed=true`.

`topology_override` 只在 `waiting_input` 且当前准入为
`adaptive_readonly_workers` 时合法，并且只允许携带
`"topology_mode":"single_controller"`。它复用已经保存和校验的 Plan，在同一 Run
中走保守单 Controller 路径；不会再次调用 Planner，也不会启动 Worker。

Human decisions use the same version/idempotency rules:

```json
{
  "command": "decision",
  "decision_action": "accept",
  "decision_request_id": "decision-request-0123456789ab",
  "finding_id": "finding-0123456789ab",
  "resolution_id": "resolution-0123456789ab",
  "branch_id": "branch-0123456789ab",
  "selected_candidate_id": "candidate-0123456789ab",
  "source_revision": "rev-0123456789abcdef",
  "feedback": "只核对这个分支，不重跑已完成分支。",
  "expected_version": 13,
  "idempotency_key": "decision-client-generated-key"
}
```

An accepted Finding decision must select one of that Finding's A/B/C options; an
accepted EvidenceResolution must reference its current server DecisionRequest,
select one owned candidate ID and carry the public source-revision token. Decline,
defer or cancel cannot carry a selected option/candidate. The server validates all
Finding/Resolution/Branch bindings and appends `decision_records[]` without
changing Branch, ArtifactVersion or external state.

When the Evidence Gate emits `next_step.decision=waiting_input`, the Snapshot
already has `control_state=paused`. `resume` must carry one waiting
`branch_id`; it authorizes only that branch's next evidence round. The round is
restricted to that Branch's `missing_file_refs`, its validated plan must cover
all of them, and other waiting branches remain unchanged. A missing, unknown or
non-waiting Branch returns 409. For backward compatibility, a resume without a
Branch selects only the first waiting branch; it never advances all branches.

`rollback` applies only to a terminal committed Run and requires
`artifact_version`. The server loads and verifies that independent
ArtifactVersion, rejects restoring the already-current version, then appends a
new `operation=rollback` TaskCommit and returns the restored brief. It does not
delete versions, undo a model call or modify workspace files. A Run retains at
most 20 TaskCommit records; reaching that bound fails closed and requires a new
independent Run instead of truncating history.

## 9. Plan policy and result validation

The provider returns a plan candidate, not the public plan. The server compiles
allowlisted intent into owned effect/gate semantics, then validates unit IDs,
dependencies, source refs, tools, logical artifacts and human gates. Raw
candidate fields and compiler errors are not public facts.

For the bounded explicit-numbered syntax, the validator also requires every
index once, one unique root unit for each `planned` item, real allowlisted refs
for each `deferred` item and no refs for `uncovered`. Dependent summary units
must contain the union of their direct predecessors' sources. The compiler may
defer a complete root unit to satisfy the round file cap; it does not split that
business requirement or silently erase it.

A plan that fails structure or deterministic validation is marked `未采用`.
The server permits at most one repair attempt, only when the same Loop budget
still has a model call and time available. Both attempts consume the budget and
produce ordered events. There is no unbounded or hidden retry loop.

The current Analyst receives safe projections only from selected refs. Each
finding requires at least one selected `file_ref`; an out-of-scope citation
fails the Run. This proves reference membership only, not entailment,
exhaustiveness, arithmetic or policy correctness.

## 10. SSE

```http
GET /v1/harness/runs/{run_id}/events?after=3
Accept: text/event-stream
```

Representative two-round success order:

```text
workspace_index
round_started
planning_started
planning_completed
plan_validation_rejected (optional, followed by one retry)
topology_admission
plan_validation
topology_confirmation_required (adaptive route stops here until confirmation)
control_topology_override_recorded (optional conservative user choice)
worker_wave_reserved (WorkUnit reservation and budget committed before dispatch)
work_unit_started (one per actually started WorkUnit)
worker_returned (one per confirmed Worker)
contribution_recorded (immutable candidate appended)
contribution_adopted / contribution_waiting / contribution_rejected
work_unit_failed (failed or checkpoint-recovered WorkUnit)
worker_wave_committed (Snapshot, WorkUnit, Contribution and result projection reconciled)
topology_workers_completed
deterministic_office_tool_started (when one fixed local capability is admitted)
run_workspace_artifact_written (for each isolated file)
deterministic_verification_completed (after all deterministic checks)
scenario_effect_failed (when the fixed builder or verifier did not complete)
scenario_effect_bounded (for an explicit external/unsupported boundary)
analysis_started
analysis_completed
analysis_structure_rejected (optional, followed by one bounded retry)
analysis_validation_rejected (optional, followed by one bounded retry)
analysis_scope_filtered (optional when all verified observed dates are outside the instruction window)
decision_gate_suppressed (optional when a proposed human Gate has no contradiction Anchor)
analysis_partial_adopted (optional when only verified Findings remain)
analysis_recovery_required (optional before a guided waiting state)
evidence_disambiguation_required (optional for multiple real source positions)
partial_artifact_saved (optional when valid work is preserved)
decision_requested (optional for a human business choice)
result_validation
evidence_gate
decision_recorded (after accept / decline / defer / cancel)
evidence_resolution_stale (when the frozen source revision changed)
evidence_resolution_rejected (when the server-recomputed candidate is invalid)
control_resume_recorded (required when evidence_gate waits for the user)
branch_resumed_from_checkpoint (when only one recovery Branch continues)
round_started
planning_started
planning_completed
topology_admission
plan_validation
topology_confirmation_required (only for adaptive_readonly_workers)
control_topology_override_recorded (optional conservative user choice)
worker_wave_reserved
work_unit_started
worker_returned (one per confirmed Worker)
contribution_recorded
contribution_adopted / contribution_waiting / contribution_rejected
work_unit_failed
worker_wave_committed
topology_workers_completed
analysis_started
analysis_completed
result_validation
evidence_gate
loop_committed
artifact_version_restored (optional later human restore)
```

For a long fixed effect such as TC-04, `deterministic_office_tool_started` is
persisted before the synchronous builder is moved to an in-process worker
thread. Its details expose the frozen source count and `external_action=false`,
but never a fabricated percentage. While the builder runs, Run GET, health and
SSE remain available. `scenario_effect_failed` records a builder/verifier
failure before the Run fail-closed path; it does not create an Artifact or an
EffectReceipt.

The fixed-capability worker thread receives only bytes and safe previews frozen from the
allowlisted Catalog before dispatch. It is not a durable execution lease: an
API process restart cannot resume an in-flight subprocess, and PostgreSQL
recovery still pauses at the existing checkpoint rather than replaying it. This
is separate from DR-0055's read-only Analyst WorkUnit ledger: a committed Analyst
Worker reservation preserves its Branch DAG and becomes an explicit recoverable
failed unit, but is likewise never auto-replayed.

TC-12 uses the same Artifact and EffectReceipt protocol rather than adding a
Scenario API. A matching ordinary instruction may produce two downloadable
Artifacts whose `source_file_refs` bind all 11 qa-003 dashboard-toolkit inputs.
`self_test.test_suites[]` is the authoritative public inventory (23/20/28,
71 total); `key_outputs` and `checks[]` project the four Vitest stages, four-file
diff, per-file coverage and independent rerun. These fields are evidence for the
fixed adapter only. They do not mean the API accepts arbitrary JavaScript or has
created a PR.

TC-11 likewise uses the ordinary Artifact and EffectReceipt protocol. Its two
downloads carry one shared `business_gate_outcome`: 18 source-derived feature
records, four formal release Gates and separate auxiliary quality metrics. A
client must derive displayed risk counts from `records[]`; report summaries are
already server-derived from that same ledger and must not assume the pinned
sample always has eight risks. PRD reason levels are source facts, not enum
defaults inferred from reason names. A
passed EffectReceipt proves nine unique deterministic checks completed; it does
not turn `business_gate_outcome.status=failed` into a release approval. A source
contract or Verifier failure keeps the Artifact and receipt failed and must not
be overridden by business decision text.

TC-07 also uses the ordinary Artifact and EffectReceipt protocol. Its two
downloads share one `legal_review_outcome` and one legal
`business_gate_outcome`. The fixed source contract is one rule Markdown plus six
unique DOCX files; the server projects 126 source-derived assessment records and
three legal review Gates. A passed EffectReceipt proves the source/rule/file
checks completed. It does not mean a document was signed, a signature was
authenticated, a lawyer qualification was confirmed or an authorization became
effective. Any source-contract or Verifier failure keeps both Artifacts and the
receipt failed even when a legal-risk summary can still be displayed for audit.

TC-06 uses the same ordinary protocol for three downloads. The fixed source
contract is two role-specific JD DOCX files plus five unique resume PDFs. The BD
report binds only the BD JD and five resumes; the text-evaluation report binds
only that JD and five resumes; the joint CSV binds all seven sources. A passed
EffectReceipt proves eleven unique source/parse/structure/privacy checks and a
110-row service-derived ledger. It does not prove resume statements are true,
the advice is fair, a candidate was hired or rejected, ATS state changed, a
background check ran or a notification was sent. A source-contract, privacy or
Verifier failure keeps all three Artifacts and the receipt failed even when old
model prose remains in an earlier Run event.

`checkpoint_recovered` may appear after an API restart backed by PostgreSQL.
It proves a persisted Snapshot was restored and the Run paused; it does not
prove an interrupted model call was resumed or replayed.

SSE `id` equals the event sequence. `after=N` returns only later events.
Heartbeats carry no business state. A terminal event is followed by final GET
reconciliation; a nonterminal interruption uses GET plus `after=N` recovery.

## 11. Error semantics

| Result | Meaning | Frontend response |
| --- | --- | --- |
| connection failure | API unreachable | keep draft; bounded automatic/explicit retry |
| workspace 503 | manifest/catalog integrity invalid | show integrity-specific fail-closed state; no model call |
| preview 404 | unknown ref | keep selection; show explicit preview error |
| preview 503 | selected byte failed integrity/safe parsing | never show stale/partial content |
| Run/SSE 404 | missing or wrong Owner | same public response; clear stale Run |
| start 409 | idempotency/contract conflict | preserve instruction/selection and reconcile |
| Task GET 404 | Task missing or wrong Owner | same public response; do not reveal Task ownership |
| Task GET 503 | Task/current Run/lineage integrity or durable read failed | keep the rendered Run, show explicit retry; never synthesize a current pointer |
| continuation 409 | parent Run or Task version changed, Branch no longer eligible, or idempotency conflicts | keep the parent/SSE generation, refresh Task and Run, then open the authoritative current Run or retry from current facts |
| control 409 | stale version or illegal transition | GET current Snapshot; preserve command draft and let the user retry |
| decision 409 | Finding/Resolution/Branch binding is stale, or option/candidate is not owned by that record | GET current Snapshot; keep the user's feedback draft and choose from current facts |
| branch control 409 | selected Branch is missing, no longer waiting or outside the current Gate | GET current Snapshot and choose a still-waiting Branch |
| artifact restore 409 | version is current, missing or fails independent-record verification | keep current pointer and history; do not fabricate restore |
| Artifact download 404 | Artifact is not owned by this Run/Owner | keep Snapshot state; do not guess another file |
| Artifact download 503 | stored bytes are missing or fail size/digest verification | show a fail-closed download error; never return partial/drifted bytes |
| `status=waiting_input` | one or more Branches could close a visible evidence gap | inspect sources, optionally steer, then explicitly resume one Branch or stop |
| passed `workspace_artifacts[]` plus `status=waiting_input` | deterministic outcome is downloadable, while Analyst audit location remains unresolved | show outcome first and group only same-source/same-failure gaps in the browser; do not change Snapshot Branches or claim `completed` |
| `next_step.recovery_kind=source_location` | legal-scope candidate could not be uniquely mapped to safe Preview | for unavailable: show one recommended Branch retry with optional details collapsed; for ambiguous: require one explicit candidate choice before accept |
| `next_step.recovery_kind=analysis_output` | provider responded twice without a usable public result structure | keep raw output hidden; show one recommended minimal-Branch retry, optional feedback or stop |
| `checkpoint_recovered` | server restored a PostgreSQL Snapshot and paused; a committed Worker reservation preserves its Branch DAG and marks only the unconfirmed WorkUnit as recovered failed | reconcile the trace; ordinary rounds resume from the safe checkpoint, while a recovered Worker unit requires a new idempotency key and current version for explicit target-only retry |
| `loop_budget_stopped` | round/call/active deadline prevents another step; `budget.stop_reason` names the actual boundary | show the precise Chinese reason, bounded brief, preserved facts and candidate Branches; create a new Branch-scoped task instead of resuming the terminal Run |
| `status=failed` | model/schema/plan/source/citation validation failed | show safe business error and no result |

See [UI-server fact matrix](contracts/UI_SERVER_FACT_MATRIX.md),
[`DR-0036`](decisions/DR-0036-outcome-first-and-layout-tolerant-evidence.md),
[`DR-0034`](decisions/DR-0034-one-action-recovery-and-explicit-source-choice.md),
[`DR-0031`](decisions/DR-0031-active-budget-and-agent-owned-gap-recovery.md)
and [current Evidence](evidence/DR-0036-TC01-OUTCOME-EVIDENCE-LOCALIZATION-EVIDENCE-20260828.md).
