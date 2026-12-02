# Demo2 FIX20-02 Selector W

Status: pre-result protocol for the additive W selector. No FIX20-02 candidate output or official score is used to define these rules.

## Input Contract

`choose_plus(task, instruction, contract, base, candidate, v_decision)` wraps the frozen FIX20-01 selector V decision. `contract` is the public CS02r contract object, with `units[].name/base/goal` and `checks[]`; source protection additionally requires the matching frozen input hash map under `contract.inputs` or `task.inputs`, and a raw source directory either in `task.source_dir`/`raw_files_dir`/`input_dir` or at the dataset's task-file location for a supplied task id. No official scorer, rubric, reference output, or model is loaded.

W reuses V's hard deliverable gate and known-check regression protection, but not V's improvement decision. Thus a complete, parseable candidate that V rejected only for having no V-level improvement may still be accepted if W adds a correct, supported result. If W has no measurable evidence or its format/target cannot be located, W explicitly inherits V's decision and reports that coverage state; it does not turn unknown into a failure or success.

## Added Checks

### Frozen Chart Audit

Only the pre-existing frozen CS chart verifiers are used for the three chart contracts: `officeval_cs_audit.verify()` for 089, and `officeval_cs_survey.verify()` for 097/099. They check source-bound series/data for 089 and each question's required chart type, placement, series, source pairs, and source worksheet preservation for 097/099. W compares each returned requirement ID before and after; only `correct` is satisfied. Existing `correct` requirements may not become non-correct, and at least one previously non-correct requirement must become `correct`. Duplicate or wrong charts are not a gain. This is exactly the frozen audit scope, not a new chart-count proxy.

The source workbook must match the frozen CS02r input hash. The verifiers read it without writing, and their own `protected`/`source_region` receipts must pass. Missing hash/source gives unknown coverage and inherits V; a hash mismatch or source-preservation failure blocks W acceptance. The chart verifier's accepted claim remains limited to its recorded per-requirement source evidence; it does not establish visual quality or completion outside those checks.

### Explicit Native Titles

For other contracts, W supports only strict, affirmative, mechanically locatable title/section requests in the public instruction:

- A specifically numbered PPT slide title set to one quoted literal, verified through that slide's native title placeholder.
- A DOCX subheading inserted under one explicitly named section, verified through native heading-style order.

The selector does not mine arbitrary quoted text, infer requested content, or judge style. Negative, optional, example, ambiguous, visual, general first-page DOCX pagination, and unsupported wording remain unknown. Existing satisfied title requirements cannot regress; an added title gate requires a newly satisfied native title/section constraint.

## Decision Rule and Diagnostics

Candidate files must pass V's hard named-file, package-parse, and exact-inventory gate. Any known V check that was already satisfied must not regress. Where a W check is covered, no previously correct W requirement may regress and at least one W requirement must become correct; failure to repair unrelated old missing requirements is not independently disqualifying. When all W evidence is absent or unknown, `accepted` inherits V, and `gate_changes.w_gate_coverage` is `inherited_v`.

The JSON-compatible result reports acceptance, gate changes, coverage, before/after checks, source-protection state, unknown reasons, and rejection reasons. Unknown means not assessed, never a positive completion claim. The call shape is `task={id, inputs, source_dir?}`, with `inputs` copied from the public manifest hash map, and the exact task contract wrapped as `{units, checks, inputs}`. W is evaluated only against synthetic fixtures and public initial task/contracts before the FIX20-02 results are opened.
