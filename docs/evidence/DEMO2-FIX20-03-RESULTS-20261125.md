# FIX20-03: paired C/D generation with frozen W selection

[selection and byte-hash freeze](../../outputs/officeval-fix20-03-20261125/selection-freeze.json) · [machine score table](../../outputs/officeval-fix20-03-20261125/score-table.json)

RawC/RawD are official scores only for fresh submitted candidate bytes; otherwise NA. PC/PD use a fresh candidate score when available and otherwise retain B. WC/WD are realized outcomes, falling back to B when W rejects or there is no fresh candidate. Invalid scorer errors remain NA. Only historical B no_submission receipts may contribute zero.

## Primary paired panel

Primary rows share one denominator: tasks with non-null B, PC, PD, WC, and WD. D−C is positive when D scores higher.

|Route|common n / 20|mean /100|labor weighted|price weighted|
|---|---:|---:|---:|---:|
|B|9/20|9.31|2.40|4.39|
|PC|9/20|6.39|1.97|3.37|
|PD|9/20|7.85|2.19|3.88|
|WC|9/20|9.31|2.40|4.39|
|WD|9/20|9.31|2.40|4.39|

## Own and paired denominators

Raw candidate scores include only fresh submitted bytes. The paired denominator intersects each route with B.

|Route|scored / own denominator|paired with B|own mean /100|B-paired mean|
|---|---:|---:|---:|---:|
|RawC|1/20|1|34.21|34.21|
|RawD|2/20|1|23.68|47.37|
|PC|11/20|11|5.23|5.23|
|PD|14/20|13|5.28|5.69|
|WC|17/20|17|12.39|12.39|
|WD|18/20|18|11.70|11.70|

## Paired comparisons

Primary pair comparisons use the single shared denominator above; paired differences are right minus left.

|Pair|common n|mean delta|wins / ties / losses|
|---|---:|---:|---|
|PC − B|9|-2.92|0 / 8 / 1|
|PD − B|9|-1.46|0 / 8 / 1|
|WC − B|9|0.00|0 / 9 / 0|
|WD − B|9|0.00|0 / 9 / 0|
|PD − PC|9|1.46|1 / 8 / 0|
|WD − WC|9|0.00|0 / 9 / 0|
|RawD − RawC (candidate-only)|1|13.16|1 / 0 / 0|

Descriptive paired fresh-return subset: 5/20 tasks had both HTTP 200 + tool return + fresh candidate bytes. This subset is descriptive, not the primary denominator.

- RawD − RawC: n=1, mean delta 13.16, wins/ties/losses 1 / 0 / 0.
- WD − WC: n=4, mean delta 0.00, wins/ties/losses 0 / 4 / 0.

## Per task

[task-level receipts](DEMO2-FIX20-03-TASKS)

|Task|C fresh / W|D fresh / W|B|Raw C|Raw D|P C|P D|W C|W D|C attempt|D attempt|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
|[officeval_001](DEMO2-FIX20-03-TASKS/officeval_001.md)|False / False|True / False|0.00|NA|NA|0.00|NA|0.00|0.00|None|200|
|[officeval_008](DEMO2-FIX20-03-TASKS/officeval_008.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|200|200|
|[officeval_010](DEMO2-FIX20-03-TASKS/officeval_010.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|200|200|
|[officeval_023](DEMO2-FIX20-03-TASKS/officeval_023.md)|True / True|False / False|0.00|NA|NA|NA|0.00|NA|0.00|200|None|
|[officeval_026](DEMO2-FIX20-03-TASKS/officeval_026.md)|False / False|False / False|23.28|NA|NA|23.28|23.28|23.28|23.28|200|200|
|[officeval_028](DEMO2-FIX20-03-TASKS/officeval_028.md)|True / False|True / False|63.27|NA|NA|NA|NA|63.27|63.27|200|200|
|[officeval_039](DEMO2-FIX20-03-TASKS/officeval_039.md)|True / True|True / True|0.00|NA|NA|NA|NA|NA|NA|200|200|
|[officeval_044](DEMO2-FIX20-03-TASKS/officeval_044.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|200|None|
|[officeval_047](DEMO2-FIX20-03-TASKS/officeval_047.md)|True / False|False / False|3.33|NA|NA|NA|3.33|3.33|3.33|200|200|
|[officeval_067](DEMO2-FIX20-03-TASKS/officeval_067.md)|True / False|True / False|60.53|34.21|47.37|34.21|47.37|60.53|60.53|200|200|
|[officeval_069](DEMO2-FIX20-03-TASKS/officeval_069.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|None|None|
|[officeval_072](DEMO2-FIX20-03-TASKS/officeval_072.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|200|None|
|[officeval_073](DEMO2-FIX20-03-TASKS/officeval_073.md)|False / False|True / False|0.00|NA|NA|0.00|NA|0.00|0.00|200|200|
|[officeval_076](DEMO2-FIX20-03-TASKS/officeval_076.md)|False / False|True / False|NA|NA|0.00|NA|0.00|NA|NA|200|200|
|[officeval_084](DEMO2-FIX20-03-TASKS/officeval_084.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|200|200|
|[officeval_089](DEMO2-FIX20-03-TASKS/officeval_089.md)|False / False|False / False|0.00|NA|NA|0.00|0.00|0.00|0.00|None|None|
|[officeval_091](DEMO2-FIX20-03-TASKS/officeval_091.md)|True / False|False / False|0.00|NA|NA|NA|0.00|0.00|0.00|200|None|
|[officeval_092](DEMO2-FIX20-03-TASKS/officeval_092.md)|True / False|False / False|0.00|NA|NA|NA|0.00|0.00|0.00|200|200|
|[officeval_097](DEMO2-FIX20-03-TASKS/officeval_097.md)|True / False|True / False|17.74|NA|NA|NA|NA|17.74|17.74|200|200|
|[officeval_099](DEMO2-FIX20-03-TASKS/officeval_099.md)|True / False|True / False|42.47|NA|NA|NA|NA|42.47|42.47|200|200|

## Verifier rule changes vs B

Where both official receipts expose matching positive `dim2_items` rules, count prior B hits lost and candidate hits gained. These are score-rule receipts, not independent semantic truth.

|Arm|tasks with comparable rule detail|prior positive hits lost|positive hits gained|
|---|---:|---:|---:|
|C|1|3|1|
|D|1|1|0|

## Calls and scorer provenance

Calls logged: 40; HTTP 200: 31; tool returned: 31; fresh submitted candidates: 17.
Complete usage receipts: 31/40; cache-hit/miss/completion tokens={'prompt_cache_hit_tokens': 0, 'prompt_cache_miss_tokens': 45717, 'completion_tokens': 37752}; estimated generation usage cost 0.7154 yuan for known receipts using the same 0.15/4.5/13.5 yuan per-million rates as FIX20-02. Missing receipt details are not zero. Candidate scoring uses local official `core.worker.run_verifier`; this evaluator makes no paid model or hosted-grader calls. Invalid scorer receipts remain NA, not zero.

Win/loss counts are descriptive for this fixed panel, not evidence of generalization. Weighted means are sensitivity analyses, not realized savings. A passed file gate or W selection does not prove semantic correctness.
