# Demo2 CS-04: frozen proposals, package versus item commits

**Formal result: splitting transactions did not repair the 089 financial task.** Under the corrected scope, its original bundles stay intact because they may share physical charts and source bindings. For the survey tasks, the initial split comparison shows more adopted individual requirements, but the 097-D gain is confounded by removing 13 out-of-package actions. A separate same-proposal control kept the transaction atomic and recovered all four allowed actions, so that gain is not evidence that fine-grained commits were needed.

## Freeze and scope

Use the same frozen CS-02r C/D proposal JSON, source workbooks, drafts, and the same v2 native binding executor. There were zero new model/API calls. C is a historical frozen counterfactual, not an author rerun. No official scores were examined to choose proposals or actions. Freeze: [v3 manifest](../../outputs/officeval-cs04-20261125/runs/v3/manifest.json), [frozen hashes and proposal inventory](../../outputs/officeval-cs04-20261125/runs/v3/freeze.json), SHA-256 `8c8e1064a87003f9251d7d57b4686e270677bc31d43c5fb9a6fcf8362b3579c3`.

The earlier [v2 run](../../outputs/officeval-cs04-20261125/runs/v2/freeze.json) is retained as diagnostic only: its 089 partial route grouped by model-proposed target/anchor and filtered actions outside the frozen package. This did not establish independence and is superseded for 089 by v3. The initial [harness wiring failure](../../outputs/officeval-cs04-20261125/PRE-RUN-HARNESS-FAILURE.md) is also retained but excluded; its Docker calls failed before the native function ran and changed no bytes.

The eight reused survey deliveries were independently rehashed from v2 and v3; all matched exactly:

|Route|Arm|097 SHA-256|099 SHA-256|
|---|---|---|---|
|atomic|C|`edadb39db8de1e5247b5c734473e2505b2a402d5e624cc04014668165e149b79`|`797ef3f95362057c7969e03625e3ef223c1d1b8d3e7256f698a801a2312fe5d2`|
|atomic|D|`c9e815b6001db3ef37871da7750850629cefb652a2c662c77df46e0a5157393f`|`6b7c7381b559406cebc63d7b090e685a2480b9b252a7dd9a880ab3e57de7ed9f`|
|partial|C|`6042d31676f3d283b0cec56809332aea57304819ffc071ab0983cbd4140a01e7`|`0775e113b57a31485b3bfbb6b2228620675954765c2c3a46a9d815f615f05792`|
|partial|D|`5c391174463b2e28cad80d12d9de7c5a0e22a26c79f77eaa44b77f6b24649fee`|`eacb4adb9ec4c324303a798e3eb6f99ba4d7e79e2e7d79b684d722fe61530efb`|

In v3, the exact complete frozen action list and exact `owned` IDs enter the same executor. No out-of-scope filtering, deduplication, target/anchor regrouping or silent repair occurs. `partial` uses the same full-package transaction on 089 because dependency independence was not demonstrated; it is deliberately the same condition as `atomic`. The 097/099 per-question results are byte-for-byte reused from v2 after a duplicate-ID audit found zero repeated IDs. If a duplicate existed, the proposal would be marked ambiguous, never reduced by selecting an occurrence. All adopted survey edits received the same source protection, chart-scope and no-regression/already-correct gates.

## Transaction counts

There are 13 frozen proposals per C or D route: 3 for 089, 4 for 097, 6 for 099. Across C and D, each policy has 26 package opportunities.

| Task | C atomic accepted / packages | C partial accepted / packages | D atomic accepted / packages | D partial accepted / packages |
|---|---:|---:|---:|---:|
|089 financial charts|0/3|0/3|1/3|1/3|
|097 questionnaire|4/4|4/4|3/4|4/4|
|099 questionnaire|6/6|6/6|4/6|4/6|
|Total|10/13|10/13|8/13|9/13|

For 089, the single accepted D package repairs the ROE series locally, but its full-task official score remains 0.00. Corrected v3 package-by-package receipts: [C](../../outputs/officeval-cs04-20261125/runs/v3/atomic/C/officeval_089/result.json), [D](../../outputs/officeval-cs04-20261125/runs/v3/atomic/D/officeval_089/result.json), and matching conservative partial replays under [partial/C](../../outputs/officeval-cs04-20261125/runs/v3/partial/C/officeval_089/result.json) and [partial/D](../../outputs/officeval-cs04-20261125/runs/v3/partial/D/officeval_089/result.json). The C/D and atomic/partial package results coincide for 089.

The v2 survey item log records 38/38 individually accepted items for C (097: 16/16; 099: 22/22), and 32/38 for D (097: 16/16; 099: 16/22). D/099's six explicit failures were q16-q19 and q24-q25, all rejected by the executor as `expected bounded literal A1 range`; no source/scope gate passed and then allowed an invalid commit. See [097 item receipts](../../outputs/officeval-cs04-20261125/runs/v2/traces/partial/officeval_097) and [099 item receipts](../../outputs/officeval-cs04-20261125/runs/v2/traces/partial/officeval_099).

## Failure mechanism

The bundle failures were concrete executor rejections, not model transport errors:

| 089 package | C frozen proposal | D frozen proposal |
|---|---|---|
|1, four owned IDs|8 actions, including 4 unowned IDs: `unexpected schema, duplicate, missing, or out-of-package id`|Exact four IDs, but target worksheet `图表` was absent: `source or target sheet absent`|
|2, ROE line|ID matched, but sheet-qualified range violated the literal A1 range contract: `expected bounded literal A1 range`|Saved and passed the local source/scope/non-regression gates|
|3, revenue/profit growth lines|`must update existing financial chart`; the offered anchor did not satisfy the executor's existing-series contract|Target worksheet `图表` was absent: `source or target sheet absent`|

All three 089 packages were indivisible in the corrected comparison, so a bad or out-of-scope action rejected every action in that package. Source protection remained true; no rejected package changed bytes. The different failure causes are retained in the [v3 receipts](../../outputs/officeval-cs04-20261125/runs/v3).

For 097-D package 1, the frozen model response had 17 IDs: 4 authorized Q6-Q9 IDs and 13 unowned Q10-Q22 IDs. The original atomic route rejected all four authorized actions. The separate [projection control](DEMO2-CS04-PROJECTION-CONTROL-20261125.md) removed only the 13 unowned actions, kept one four-action transaction, and passed all four; official score rose 0.00 to 12.90 with no new model call. In the v2 partial route, those same out-of-package actions were filtered and authorized IDs then committed separately. Thus the partial-route difference changes both scope filtering and transaction granularity; it cannot identify fine granularity as the cause. The separate 12.90 control shows the recovery did not require independent commits.

For 099-D, the six failed IDs above remain explicit at the independent item level. Splitting saved some other chart items but did not add accepted packages or official points versus atomic. This is not proof that arbitrary independent editing is safe: transaction independence is specific to these distinct question row blocks and frozen checks.

## Official scores

Same deterministic OfficeVal task verifier. Scores are normalized score × 100. The panel denominator is **20 tasks**, not 20 accepted edits; task 076 is NA and excluded from means. For inactive tasks, reuse requires same task/status and exact artifact bytes. The three active tasks were rescored from final bytes. Full raw results and grader receipts are in [official-scores.json](../../outputs/officeval-cs04-20261125/runs/v3/official-scores.json) and each treatment's `grader/` directory.

| Task | Seed | C atomic | D atomic | C partial | D partial |
|---|---:|---:|---:|---:|---:|
|001|0.00|0.00|0.00|0.00|0.00|
|008|0.00|0.00|0.00|0.00|0.00|
|010|0.00|0.00|0.00|0.00|0.00|
|023|0.00|0.00|0.00|0.00|0.00|
|026|23.28|23.28|23.28|23.28|23.28|
|028|63.27|63.27|63.27|63.27|63.27|
|039|0.00|0.00|0.00|0.00|0.00|
|044|0.00|0.00|0.00|0.00|0.00|
|047|3.33|3.33|3.33|3.33|3.33|
|067|60.53|60.53|60.53|60.53|60.53|
|069|0.00|0.00|0.00|0.00|0.00|
|072|0.00|0.00|0.00|0.00|0.00|
|073|0.00|0.00|0.00|0.00|0.00|
|076|NA|NA|NA|NA|NA|
|084|0.00|0.00|0.00|0.00|0.00|
|089|0.00|0.00|0.00|0.00|0.00|
|091|0.00|0.00|0.00|0.00|0.00|
|092|0.00|0.00|0.00|0.00|0.00|
|097|0.00|12.90|0.00|17.74|17.74|
|099|0.00|42.47|35.62|42.47|35.62|
|**Scored tasks**|**19/20**|**19/20**|**19/20**|**19/20**|**19/20**|
|**Mean /100 over scored tasks**|**7.92**|**10.83**|**9.79**|**11.08**|**10.72**|

On the triggered three-task subset, means are seed 0.00, atomic C/D 18.46/11.87, and partial C/D 20.07/17.79. Across the full panel, partial-minus-atomic is +0.25 points for C and +0.93 for D, but the only score change is on 097; 089 remains 0.00 and 099 is unchanged. This panel does not establish general gains, and the extra D/097 points cannot be attributed to splitting alone.

## Test and artifacts

`python -m pytest -q tests/test_officeval_cs04.py`: **2 passed** (one existing unknown `asyncio_mode` config warning). The live executor test produced 12 formal 089 package executions (3 packages × C/D × two policy labels), reused the v2 frozen survey outcomes with zero duplicate IDs, and rescored the complete 20-task panel. No new API/model calls. Diagnostic v2 attempts are retained but excluded from formal 089 counts.
