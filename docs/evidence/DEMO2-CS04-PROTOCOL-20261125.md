# Demo2 CS-04 protocol: atomic package versus independent commits

## Question and scope

CS-02r's 13 submitted C/D chart-binding packages were rejected in full or partially accepted by the native executor. This counterfactual tests whether a package transaction boundary, rather than a new proposal, explains the usable-result gap. The panel remains OfficeVal's same frozen 20 tasks; only the already-triggered 089, 097 and 099 workbook tasks are re-executed. The other 17 C/D deliveries and scores are byte-identical carry-forwards from CS-02r. This is not a rerun by the original authors: C is a frozen historical counterfactual.

## Frozen inputs and no-new-call rule

Use the exact CS-02r C/D proposal JSON and source workbook/draft bytes, with same recorded model prompts and no new model/API calls. Verify proposal file SHA-256, source/draft file SHA-256, task list, and method hashes from the CS-02r manifest before execution. Both treatments use the exact same `officeval_cs_bind_action_v2.py` native executor, the existing source/scope audits, and the existing requirement gate. No official score is consulted for proposal selection or execution.

## Treatments

`atomic` submits each frozen proposal as its original CS-02r package. Any schema, ID, source, scope, protection, regression, or no-new-correct failure rejects the whole package and leaves the prior accepted state unchanged.

`partial` filters proposals to IDs owned by that frozen package and attempts independent requirements with the same v2 executor. The commit unit is one requirement for 097/099. For 089, actions sharing the same physical target-sheet anchor are indivisible groups; this conservatively preserves shared-graph dependencies rather than pretending chart placements can be committed independently. Every unit must independently pass the same protected-source, scope, no-regression/already-correct, and newly-correct gates. Any failed unit remains explicit; no implicit repair or fallback binding is allowed.

Both policies use C's frozen package order and D's frozen proposal set, start from the same CS-02r seed artifact, and never allow a rejected candidate to become the next input. Proposals are historical evidence, not independent model samples. No retries, rerolls, calls to a new API, or score-driven changes are allowed.

## Outcomes and scoring

Record proposal/action/package counts, executor receipts, accepted/rejected transactions, per-requirement initial/final states, newly-correct/regressed/out-of-scope counts, protection and scope results, and final file hashes. Score each changed active-task delivery with the same official OfficeVal verifier; only reuse prior task scores for exact same-task, same-status, filename-and-SHA256-identical bytes. Preserve 076 as NA. Report per-task official scores and the 20-task panel denominator (including the NA), plus the three-task triggered subset separately. This measures transaction policy under frozen proposals, not general capability or prospective authorship quality.

## Hash freeze

The runner writes `outputs/officeval-cs04-20261125/freeze.json` before the first executor invocation. Its hash binds this protocol, method files, CS-02r manifest, all frozen proposal files, and the three source/draft workbooks. The hash and timestamp are retained in the result manifest.
