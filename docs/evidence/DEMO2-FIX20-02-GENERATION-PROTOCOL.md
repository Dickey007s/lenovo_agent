# FIX20-02 Structured Candidate Generation Protocol

## Question and scope

FIX20-01 used one genuine model request for every frozen task, but all 20 tool returns only inspected inputs and produced no changed candidate. FIX20-02 is a distinct follow-up arm, not a retry or continuation of those opportunities. It gives the same fixed 20 tasks one new request each under an explicit structured-edit action contract. No third request is permitted.

## Baseline, source, and frozen scope

Use the task IDs, instructions, input files, and output contracts from `outputs/officeval-cs02r-20261124/manifest.json`. The starting B artifact is the same frozen CS-04 partial/C delivery used by FIX20-01. Copy/use it read-only. Bind and verify its result-recorded file hashes and all source input hashes before the first request. The FIX20-01 `attempt.json` and bounded `sandbox_output` are retained as the observation record; provide at most 3,000 characters of that output as source-inspection context to FIX20-02. This context contains no official score or grader feedback and is explicitly labeled as inspection-only, not a quality signal. Record its source hash and usage separately from new calls.

## One-call structured edit

For each task send exactly one Chat Completions request using the existing `deepseek-v4-pro` configuration, `submit_artifact_patch` required tool schema, 12,000-token limit, and disabled thinking. Do not retry transport, HTTP, malformed output, incomplete edits, or failed mutations. The prompt includes the original task instruction, manifest-owned output `name`/`base`/`goal` records, the bounded FIX20-01 observation, and the actual edit contract: submit one `{target, mutation}` per output; `mutation` is a Python function body that mutates the provided DOCX `Document`, PPTX `Presentation`, or XLSX `Workbook` in place. The secured adapter loads an existing C draft when present, otherwise loads that unit's `base` from the original read-only input. This permits both bounded revisions and no-draft creation without a separate inspection turn. Never provide official rubric, scores, hidden solutions, or evaluator output.

Run mutations only through `officeval_hg_mutate.execute`, which wraps the existing hash-checked OfficeVal image, `officeval_patch_sdk.py`, and independent readability gate. The model cannot access the host or network; inputs and SDK are mounted read-only; output is an isolated temporary directory. Accept only unique declared target names. Preserve SDK receipts and rejected/unsubmitted targets. If at least one authorized output changes, assemble the complete authorized snapshot from accepted edits plus unchanged C delivery files or declared base inputs; separately record `changed_files`, `missing_files`, and the filename-to-SHA-256 `files` map. If nothing changes, the candidate is unavailable and `files` stays empty; never pass through the B seed as a new candidate.

## Preflight and outputs

Before any model request, offline-smoke the actual structured-edit adapter on temporary clones: an empty-draft eight-file DOCX task, a PPTX, and an XLSX. Require all smoke edits to be saved and structurally readable; do not call the model or grader in smoke. Write results only under `outputs/officeval-fix20-02-20261125/`, after preflight succeeds. Freeze the protocol, runner, executor, SDK, transport schema, CS-02r manifest, FIX20-01 observation hashes, input hashes, B artifact hashes, and image ID before the first request. Keep one `attempt.json` and `result.json` per task, plus `delivery/` only when a changed candidate exists. Record request count, returned tool, failure, per-task and aggregate token usage, executor/gate receipts, candidate SHA-256 and edit/missing file lists. No official evaluation result is generated or available to the writer.

## Interpretation boundary

This arm tests whether an executable structured edit action changes candidate availability under a single new model opportunity. It does not show semantic correctness, business usefulness, general Office-editing ability, or quality gains. The B baseline and FIX20-01 inspection cost remain separately identified; failed or unchanged requests remain in the 20-task denominator.
