# FIX20-04 preregistered local scoring protocol

## Frozen question and arms

This is a fixed-panel paired comparison on the existing ordered 20-task FIX20 panel. B is the exact CS-04 `partial/C` seed. F is a newly generated whole-task arm over all 20 inputs, using the same round procedure as FIX20-03 C. L is the localized arm, allowed to edit only explicitly eligible missing identifiers; unsupported tasks abstain and retain B in the realized route. A is a no-model adapter arm applying the same L adapters to all verified missing identifiers with the same guards and baseline fallbacks. The run creates 60 decisions: F/L/A for every task. No paid model calls are authorized by this scoring protocol.

R is a derived policy, not an additional generation: accept F on tasks whose L result explicitly marks the task eligible; otherwise retain B. This makes R−F the effect of accepting F only on L-eligible tasks, L−R the localized-route comparison under this eligibility rule, and L−A the measured difference associated with LLM selection, subject to any batch-verification/fallback confounding. Eligibility is not successful execution: actual arm status and candidate receipts are reported separately. A and L use identical adapter rules; their difference must not be over-interpreted as a general value-of-LLM claim.

The historical FIX20-03 `gate-replay/score-table.json` PC (direct C) arm is reported only as a descriptive historical reference. It is not the newly run F arm, and historical baseline reuse is never counted as improvement.

## Selection and byte freeze before grading

Do not score until the user confirms generation, selection, and outputs are complete and `outputs/officeval-fix20-04-20261125/freeze.json` exists. The `freeze` step validates all 60 result receipts, verifies each physical delivery inventory against its result hash map, checks declared filenames against the CS-02r task contract, binds B bytes and historical B grade receipts, verifies each arm result is bound to the generation freeze, reads L eligibility from the explicit exposed `result.eligible` field and checks it against `freeze.json`, and freezes hashes for all inputs/results. A non-submitted arm may have staged physical files only when they exactly equal the complete B seed and its result claims that exact full seed. Extra physical files, partial seed staging, missing candidates, mismatched hashes, or undeclared names fail closed; no nonexistent candidate is scored.

`formal/selection-freeze.json` is immutable and contains the generation-freeze hash. Any generation freeze, result receipt, or candidate byte mutation after freeze blocks grading. No score-derived decisions feed selection.

## Official scoring and score semantics

Run all formal work with the same-byte scorer environment at `outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe`. Verify package/module provenance and rerun the historical FIX20-02 officeval_067 submitted candidate; the full official projection and normalized score must match its historical receipt before any candidate grading.

- B reuses the exact CS-04 partial/C official grade bound to its complete seed hashes.
- RawF, RawL, and RawA grade every unique new candidate byte snapshot, including valid zero scores. A no-candidate, unchanged seed, non-submitted result, or invalid grader result is NA, not zero.
- F/L/A realized routes use a fresh candidate grade when there is a new submitted byte snapshot; otherwise they retain B. A scorer failure on a fresh candidate remains NA rather than falling back to B.
- R is F for explicitly L-eligible tasks, otherwise B. Its component scores use the same frozen B and F receipts.
- If arms have identical task and complete filename/hash snapshots, score that unique candidate once and reuse the same bound grade receipt.
- The machine table `outputs/officeval-fix20-04-20261125/formal/score-table.json` stores 20 rows on a 0-100 scale; null is NA. The official Markdown report links each task's raw arm result receipts and score receipts.

Primary realized-arm means use one common finite-case denominator for B/F/R/A/L. Report each route's own and B-paired denominator, equal/labor/price weighted means, pairwise L−B, F−B, L−F, R−F, L−R, and L−A deltas with finite pairwise n and wins/ties/losses. Show eligible and abstain strata from the exposed L result. Historical PC is separately descriptive. Weighted means are sensitivity analyses, not realized savings. Fixed-panel official scores do not establish semantic correctness, generalization, or user benefit.

## Execution order

After the generation owner confirms all 60 outputs and selection are complete:

```powershell
outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe scripts/experiments/officeval_fix20_local_score.py freeze
outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe scripts/experiments/officeval_fix20_local_score.py positive-control
outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe scripts/experiments/officeval_fix20_local_score.py grade
```

Do not rerun immutable steps over existing outputs. Preserve invalid scorer receipts and report their score as NA. This script makes no paid model or hosted-grader calls.
