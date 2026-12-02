# FIX20-03 Paired Writer-Context Protocol

## Question and estimand

FIX20-03 compares one writer opportunity per author context on the frozen FIX20 panel. Each of the same 20 tasks receives exactly two requests: C (the original CS-04 partial delivery, with the FIX20-01 source-inspection observation placed in reconstructed prior context) and D (the identical task packet supplied as a fresh handoff). The primary contrast is paired candidate quality after a separately frozen selection rule; candidate availability is reported separately. This is a single fixed development panel, not a claim about new tasks.

## Frozen public packet and context limitation

Before any FIX20-03 request, freeze one identical public requirement packet per task containing the original task instruction; each manifest-owned output target, base, and goal; exact source/input and starting-delivery hashes; the bounded FIX20-01 sandbox observation; and deterministic, bounded pre-edit Office observations from the existing hash-checked inspector. Observations are inspection facts, not quality signals. Explicitly identify the declared target(s) as intended edits, and the observable pre-edit content/structure as preservation context except where the instruction requests changes. Do not include official scores, rubric, evaluator output, hidden solution, or FIX20-02 outcomes.

The FIX20-01 files retain only the bounded sandbox output, not the actual model messages, tool arguments, or complete online conversation. Therefore C is an explicitly labeled reconstructed inspection receipt in an assistant message position; this is not original assistant wording and invents no plan. D receives the identical receipt text in a fresh user handoff position. The preceding user instruction and final edit command are identical. This is a context-placement approximation, not a replay of an original continuous session. C and D use the same current system prompt, task packet, tool schema, model, and mutation executor.

## One opportunity per arm

Use the same configured `deepseek-v4-pro`, required `submit_artifact_patch` tool, 12,000-token limit, and disabled thinking as FIX20-02. Each call may submit one executable Python mutation per authorized output. Apply edits only through `officeval_hg_mutate.execute`, against a fresh copy of the exact C seed for each arm or the declared original base when no seed file exists. Never use C's candidate as D's starting point. No retries for transport, HTTP, malformed output, incomplete edits, or failed mutations. Transport failures remain in the denominator and no substitute candidates are created.

Counterbalance request order by frozen manifest position: even-index tasks C then D; odd-index tasks D then C. Run one task pair at a time (two in-flight calls maximum); preserve a once-only request ledger to prevent duplicate calls. Any interrupted/unknown request is recorded without retry. Each task/arm has its own `attempt.json`, `result.json`, and `delivery/` only if an authorized byte changed. The result schema uses filename-to-SHA-256 `files`, `candidate_available`, `changed_files`, `missing_files`, `seed_files`, and `failure_category`. The attempt schema records one request attempt, transport/tool/usage, mutation hashes, executor receipt, saved names, and failure. No grading occurs in this protocol or runner.

## Preflight and immutable freeze

Offline-smoke actual edits on temporary DOCX, PPTX, and XLSX copies with zero model and grader calls. Before live requests, hash and freeze this protocol, runner, executor, SDK/transport, CS-02r manifest and inputs, task instructions, C seed, FIX20-01 observation records, both prepared requirement packets, smoke receipt, and container image ID. Write only below `outputs/officeval-fix20-03-20261125/`; do not alter FIX20-01, FIX20-02, or original inputs. If this output root already contains anything other than the preflight receipt before the freeze, stop rather than overwrite.

## Interpretation boundary

Changed bytes, readability, and candidate availability are not correctness. Report actual API attempts, returned tool calls, usage, transport errors, mutations, and absent candidates separately. Comparison and official grading are a later, independent stage after outputs and selection are frozen. Do not calculate, inspect, or expose scores during generation.
