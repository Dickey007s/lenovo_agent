# FIX20-03 paired C/D evaluation protocol

## Question and frozen panel

FIX20-03 compares two generated branches, C and D, on the exact 20-task panel, input contracts, instructions, and B seed used by FIX20-02. It evaluates the same frozen `choose` + `choose_plus` W policy on each branch. This is a paired fixed-panel experiment, not a generalization claim.

The evaluator reads the exact `outputs/officeval-cs02r-20261124/manifest.json` bound by FIX20-03 `freeze.json` and verifies the generated manifest has the same ordered task IDs. B is the immutable `outputs/officeval-cs04-20261125/runs/v3/partial/C` seed and must match the FIX20-02 frozen B hash map task by task. The current FIX20-02 selector, additive W selector, and their source audit helpers are SHA-256 checked against FIX20-02's frozen method map before any decision is made.

## Selection-before-grading gate

Do not score while either generation branch is still running. Once all 40 task result and attempt receipts are present, run only the `select` step. It validates physical delivery bytes against result hash maps, compares them to the frozen B bytes, and executes the unchanged FIX20-02 V and W selectors locally. It records every B/C/D snapshot hash, result/attempt receipt hashes, and each V/W decision in `outputs/officeval-fix20-03-20261125/selection-freeze.json`.

The selection step refuses to proceed if C/D grader output already exists. A non-submitted result that explicitly claims no candidate may retain an on-disk delivery only when its complete file inventory and hashes exactly equal the B seed; those unchanged bytes do not count as a new candidate. Any other unsubmitted delivery mismatch fails closed. The selection step does not call the official scorer or any model. Selection freeze is immutable and is the input to the subsequent grading step. No score, score-derived label, or prior grader feedback is passed to either selector.

## Score semantics

- `B` is the existing official score for the exact frozen seed. Historical `no_submission` represented in a prior B receipt may remain zero; it is not reinterpreted as a new candidate score.
- `RawC` and `RawD` are official scores for fresh, different submitted bytes only. A missing candidate is `null`/NA, not zero.
- `PC` and `PD` match FIX20-02's P route: use a fresh candidate's official score when one exists, otherwise retain B. A scorer error on fresh bytes is NA, not a fallback to B.
- `WC` and `WD` are realized scores under W. If W rejects a fresh candidate or there is no fresh candidate, the result retains B. If W accepts, the official score of the accepted bytes is used.
- A malformed or failed official score receipt is NA. It must never be converted to zero.
- A C and D candidate with identical task + complete filename/hash snapshot is scored once and the same receipt is reused. B scores are reused from existing frozen receipts; no duplicate official scoring is needed.
- All scoring runs through the repository's local official `core.worker.run_verifier` path under the existing Windows `.venv`. The evaluator makes no paid model or hosted-grader calls.

`outputs/officeval-fix20-03-20261125/score-table.json` is the machine-readable 20-row table. Its rows use `task`, `B`, `RawC`, `RawD`, `PC`, `PD`, `WC`, and `WD`, with 0-100 scores and JSON `null` for NA. The primary report compares B/PC/PD/WC/WD on one shared non-null denominator, including D−C direction, own and B-paired denominators, labor/price-weighted sensitivities, and wins/ties/losses. It also reports the descriptive subset where both HTTP/tool calls returned and both branches produced fresh bytes. Individual task Markdown receipts link attempts, results, the selection freeze, and official grade receipts. Where both official receipts expose matching positive verifier rules, it counts prior hits lost and new hits gained; this is verifier-receipt evidence, not independent semantic truth.

## Execution

After generation completion, with no other grading session active:

```powershell
\.venv\Scripts\python.exe scripts\experiments\officeval_fix20_pair_evaluate.py select
\.venv\Scripts\python.exe scripts\experiments\officeval_fix20_pair_evaluate.py grade
```

Do not rerun either step over existing immutable receipts. If a validation or scorer error occurs, preserve the failing receipt and keep its score NA for explicit review.

## Interpretation boundary

W's file/structure checks are not semantic correctness. A score difference is evidence only for this frozen task panel, seed, generation run, and official verifier. Weighted averages are sensitivity analyses, not realized savings. The both-calls-returned/fresh-candidate subset is descriptive and is not the primary denominator. This evaluation does not establish user benefit, production readiness, or multi-agent net benefit.
