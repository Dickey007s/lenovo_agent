# FIX20-04 Official Local Scoring

[Scoring byte freeze](../../outputs/officeval-fix20-04-20261125/formal/selection-freeze.json)
 · [Generation freeze](../../outputs/officeval-fix20-04-20261125/freeze.json)
 · [Machine score table](../../outputs/officeval-fix20-04-20261125/formal/score-table.json)

F is the new matched whole-task arm; L is the localized arm; A is the no-model adapter arm; R takes F only for L-eligible tasks and otherwise retains B. Raw* is the official grade of fresh, different submitted bytes only. Invalid grader output is NA. B is the exact CS-04 partial/C seed. Historical FIX20-03 direct C (PC) is descriptive only and is not treated as an improvement.

## Common finite panel

All five realized routes use one common finite denominator: 19/20.

|Route|common n|equal weight|labor weighted|price weighted|
|---|---:|---:|---:|---:|
|B|19|11.08|6.52|6.39|
|F|19|10.17|9.36|7.98|
|R|19|9.70|6.26|5.71|
|A|19|11.08|6.52|6.39|
|L|19|11.08|6.52|6.39|

## Own and paired denominators

|Route|scored /20|paired with B|own mean|B-paired mean|
|---|---:|---:|---:|---:|
|B|19/20|19|11.08|11.08|
|RawF|12/20|11|15.33|13.70|
|RawL|0/20|0|NA|NA|
|RawA|1/20|1|0.00|0.00|
|F|20/20|19|11.32|10.17|
|R|19/20|19|9.70|9.70|
|A|19/20|19|11.08|11.08|
|L|19/20|19|11.08|11.08|

## Paired deltas

Positive delta favors the left-hand route. Wins/ties/losses are task counts on each pair's finite intersection.

|Delta|n|mean points|wins / ties / losses|
|---|---:|---:|---|
|L − B|19|0.00|0 / 19 / 0|
|F − B|19|-0.92|1 / 15 / 3|
|L − F|19|0.92|3 / 15 / 1|
|R − F|19|-0.47|2 / 16 / 1|
|L − R|19|1.39|1 / 18 / 0|
|L − A|19|0.00|0 / 19 / 0|

## L Eligibility Strata

Eligibility is read from the exposed L result receipt, never inferred from file presence.

Execution status is separate from eligibility. L marks two cases eligible, but both L runs failed with `unowned_id`; the other 18 L results are `abstain`. Across arms, F returned 12 submitted, 6 no-change, and 2 failed; L returned 18 abstain and 2 failed; A returned 18 abstain, 1 failed, and 1 submitted. The L-eligible label therefore does not mean a localized artifact was produced.

|Stratum|tasks|B|F|R|A|L|
|---|---:|---:|---:|---:|---:|---:|
|Eligible|2|30.26|17.11|17.11|30.26|30.26|
|Abstain|18|8.83|10.68|8.83|8.83|8.83|

## Per Task

|Task|L decision|B|F|R|A|L|F result|L result|A result|
|---|---|---:|---:|---:|---:|---:|---|---|---|
|officeval_001|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_001/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_001/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_001/result.json)|
|officeval_008|abstain|0.00|29.92|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_008/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_008/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_008/result.json)|
|officeval_010|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_010/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_010/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_010/result.json)|
|officeval_023|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_023/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_023/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_023/result.json)|
|officeval_026|abstain|23.28|23.28|23.28|23.28|23.28|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_026/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_026/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_026/result.json)|
|officeval_028|abstain|63.27|63.27|63.27|63.27|63.27|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_028/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_028/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_028/result.json)|
|officeval_039|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_039/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_039/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_039/result.json)|
|officeval_044|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_044/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_044/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_044/result.json)|
|officeval_047|abstain|3.33|0.00|3.33|3.33|3.33|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_047/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_047/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_047/result.json)|
|officeval_067|eligible|60.53|34.21|34.21|60.53|60.53|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_067/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_067/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_067/result.json)|
|officeval_069|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_069/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_069/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_069/result.json)|
|officeval_072|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_072/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_072/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_072/result.json)|
|officeval_073|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_073/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_073/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_073/result.json)|
|officeval_076|abstain|NA|33.33|NA|NA|NA|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_076/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_076/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_076/result.json)|
|officeval_084|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_084/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_084/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_084/result.json)|
|officeval_089|eligible|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_089/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_089/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_089/result.json)|
|officeval_091|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_091/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_091/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_091/result.json)|
|officeval_092|abstain|0.00|0.00|0.00|0.00|0.00|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_092/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_092/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_092/result.json)|
|officeval_097|abstain|17.74|0.00|17.74|17.74|17.74|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_097/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_097/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_097/result.json)|
|officeval_099|abstain|42.47|42.47|42.47|42.47|42.47|[result](../../outputs/officeval-fix20-04-20261125/F/tasks/officeval_099/result.json)|[result](../../outputs/officeval-fix20-04-20261125/L/tasks/officeval_099/result.json)|[result](../../outputs/officeval-fix20-04-20261125/A/tasks/officeval_099/result.json)|

## Raw Candidate Grades

Only fresh submitted byte snapshots receive raw candidate grades; absent, unchanged, and invalid grades remain NA. Identical task+byte snapshots share one official grade receipt.

All 13 unique fresh task-byte candidates were graded successfully (12 F and 1 A); valid zero scores remain real zeros. L produced no new candidate bytes because both explicitly eligible runs failed before delivery.

|Task|Raw F|Raw L|Raw A|
|---|---:|---:|---:|
|officeval_001|NA|NA|NA|
|officeval_008|[29.92](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_008/3f2a0514a9d2c179d0f86ea6d381214200226e76fd60128dcffe35a7848a9d78.json)|NA|NA|
|officeval_010|NA|NA|NA|
|officeval_023|NA|NA|NA|
|officeval_026|[23.28](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_026/da774dd9b175d0328f3b514ad5f5c97d873dd15432ada8ff234770ab6f4fd801.json)|NA|NA|
|officeval_028|[63.27](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_028/66ec6a9f8f8f12f5d06f19b5b83f4aa1e866462b96598a1dd09125037359e4da.json)|NA|NA|
|officeval_039|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_039/148dde7280776f80465bd82d332753edbfefc17e0a3cdfd905018c5442b168e9.json)|NA|NA|
|officeval_044|NA|NA|NA|
|officeval_047|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_047/b090271d9eab86904d750634b170b0ce4debddebafbd15e86700be3e9a599d2f.json)|NA|NA|
|officeval_067|[34.21](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_067/238abf404b78ffc419f6a4e73f386f4556932b7c447031f0ef6a43dc44e5bc6e.json)|NA|NA|
|officeval_069|NA|NA|NA|
|officeval_072|NA|NA|NA|
|officeval_073|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_073/ed59f9089021e49fec7cd957767681eac4e83f4ed2d79aa260a2e81eb64c531c.json)|NA|NA|
|officeval_076|[33.33](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_076/931c5ff19d2835621038b5055cea1a1d3dae7447ce3be8bbb3f10f9422c5ba15.json)|NA|NA|
|officeval_084|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_084/10768393d9859e4037e701f46f5bcca541f3123c92da0b1c7cca88218d6cbe77.json)|NA|NA|
|officeval_089|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_089/42ca862b16305bb18759a9394e979c06b2af045c0e99373f4ec78d95ca53be03.json)|NA|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_089/abce2491876fe0b57122fdaf47f64ff7d32dfb7ba0bd249b1dd478b6f43c775f.json)|
|officeval_091|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_091/f45e38fca01517c0ff03fa9ae58e76b491f79a800230f03a32ef43be8a7d382f.json)|NA|NA|
|officeval_092|NA|NA|NA|
|officeval_097|[0.00](../../outputs/officeval-fix20-04-20261125/formal/candidate-grader/officeval_097/5f623185f24aa2567932cb2a1a2cf4da06dac960c52894a33ba39facd9f436d4.json)|NA|NA|
|officeval_099|NA|NA|NA|

## Historical FIX20-03 C (PC)

Descriptive historical rows with finite B and PC: 19/20. This older single-arm score is not paired as a newly generated F and is not counted as an improvement or a current route.

|Task|historical PC|B|
|---|---:|---:|
|officeval_001|0.00|0.00|
|officeval_008|0.00|0.00|
|officeval_010|0.00|0.00|
|officeval_023|0.00|0.00|
|officeval_026|23.28|23.28|
|officeval_028|63.27|63.27|
|officeval_039|0.00|0.00|
|officeval_044|0.00|0.00|
|officeval_047|0.00|3.33|
|officeval_067|34.21|60.53|
|officeval_069|0.00|0.00|
|officeval_072|0.00|0.00|
|officeval_073|0.00|0.00|
|officeval_084|0.00|0.00|
|officeval_089|0.00|0.00|
|officeval_091|0.00|0.00|
|officeval_092|0.00|0.00|
|officeval_097|0.00|17.74|
|officeval_099|21.92|42.47|

Scoring used the local official verifier only; no paid model or hosted grader was called. Weighted means are sensitivity analyses, not savings. Fixed-panel scores, eligibility, and verifier output do not establish generalization, semantic correctness, or user benefit.
