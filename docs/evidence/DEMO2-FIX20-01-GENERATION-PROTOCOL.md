# FIX20-01 Candidate Generation Protocol

## Question and scope

Can one genuine, bounded model attempt per task produce a candidate delivery across the frozen CS-02r 20-task panel, including tasks without an existing draft? The treatment is one `deepseek-v4-pro` API request for each of the 20 fixed task IDs. There is no resampling, repair call, score-directed selection, or evaluation-time model access. A failed request or unusable candidate remains a recorded outcome and consumes that task's opportunity.

## Frozen task, source, and contract

The task list, public task instructions, source files, and output contracts are taken from `outputs/officeval-cs02r-20261124/manifest.json` and its frozen OfficeVal dataset. The pre-existing C delivery under `outputs/officeval-cs04-20261125/runs/v3/partial/C/<task>/delivery` is copied into a new isolated candidate workspace; it is never edited in place. If it contains files, the single model action is a bounded revision of those files against the same task instruction. If it is empty, that same action creates the requested deliverable(s). The model receives no official rubric, score, grader output, hidden task solution, or evaluator feedback.

## Model and execution

Use the existing `.env` API configuration without logging credentials. Require the configured model to equal `deepseek-v4-pro`. For each task, issue exactly one Chat Completions request with the existing `execute_python` tool contract and the fixed OfficeVal sandbox system prompt. Do not retry HTTP errors or malformed tool output. If a valid tool call is returned, execute it once in the existing no-network, read-only-input, resource-limited OfficeVal container. `/input` is the frozen source; `/out` is the isolated candidate area, preseeded only with the copied C delivery. The request may create or revise deliverables only; no external action is permitted. A sandbox error, no-op, absent/invalid tool call, or empty delivery is retained as failure/no-submission, not retried.

## Outputs and audit

Write to `outputs/officeval-fix20-01-20261125/` only. Before the first API call, create a freeze record binding the protocol, runner, CS-02r manifest, 20 task instructions and input hashes, source C result/delivery hashes, and container image ID; verify input and parent artifact hashes against their frozen manifests/results first. Per task, retain one `attempt.json` with request-attempt count (0 or 1), returned tool name/status, usage if returned, sandbox exit status and bounded diagnostic, changed/deleted file names, and a failure category when applicable. Output names are limited by the manifest-owned deliverable contract. If any authorized output changed or was deleted, `delivery/` contains the complete resulting authorized file snapshot, including unchanged seeded files; `result.json` contains the standard `files` filename-to-SHA-256 map, separate `changed_files`/`deleted_files`, and `candidate_available`. If no authorized change was made, `files` and `delivery/` remain empty: a pre-copied seed is not misreported as a candidate. Include no official score or grader receipt in this output. Original CS-04 and CS-02r artifacts remain unchanged.

## Interpretation boundary

This is a candidate-generation arm, not a quality claim. One attempted API request does not guarantee a provider invocation was processed; record call outcome separately. Candidate presence, a clean sandbox exit, and structural readability do not imply task correctness. Evaluation must be performed independently after all candidates are frozen, without sending grader/rubric information to the model. Include all 20 tasks in the denominator and report missing/failed submissions explicitly.
