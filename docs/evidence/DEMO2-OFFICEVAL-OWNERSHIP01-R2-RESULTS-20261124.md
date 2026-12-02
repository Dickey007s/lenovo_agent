# OfficeVal ownership record | officeval-ownership01-20261124-r2

本表只读取冻结的 `manifest.json`、结果、交件哈希、writer 回执和独立 grader JSON；不启动实验，也不读取 grader 实现。
DOCX 保真项在有界 ZIP/XML 读取后比较 `word/document.xml` 中全部 `w:t` 与段落文本。它只说明结构化正文是否保留，不证明业务准确性、格式正确性或用户满意度。

模型：`deepseek-v4-pro` ；镜像：`sha256:a1e700505349d9e542a0cf90a120dd357af1b94d64b89eb421687121f984ed73` ；任务：2

## Scores

|task|arm|status|official score/max|normalized /100|dim1|files|owned coverage|physical calls|logical calls|reuse|
|---|---|---|---:|---:|---|---:|---:|---:|---:|---|
|officeval_002|S|no_submission|NA|0.00|None|0|0/1|3|3|none|
|officeval_004|S|no_submission|NA|0.00|None|0|0/2|3|6|unit-1\reuse.json|
|officeval_002|D|no_submission|NA|0.00|None|0|0/1|0|3|unit-1\reuse.json|
|officeval_004|D|submitted|0/59|0.00|False|1|1/2|6|6|none|

## Calls and Usage

|arm|physical calls|logical calls|physical hit/miss/out|logical hit/miss/out|physical estimate (CNY)|logical estimate (CNY)|
|---|---:|---:|---|---|---:|---:
|S|6|9|3072/13883/1807|3072/17986/2318|0.0873|0.1127|
|D|6|9|2048/10566/3033|2048/16033/4192|0.0888|0.1290|

Rates are the previous trial estimate: 0.15 / 4.5 / 13.5 CNY per million cache-hit / uncached-input / output tokens. These are estimates, not invoices. Physical totals are unique receipts in this root; logical totals include reuse receipts and therefore reflect per-policy accounting.

## Failures and Preservation

- `S/officeval_002` failures: unit-1\step-2.json rc=120; hash errors: none
- `S/officeval_004` failures: unit-2\step-1.json rc=120; unit-2\step-2.json rc=120; unit-2\step-3.json rc=120; hash errors: none
- `D/officeval_004` failures: unit-2\step-1.json rc=120; hash errors: none
- `D/officeval_004` `毕业实习报告.docx` -> `毕业实习报告.docx` (exact): unchanged file bytes `False`, body text equal `True`, paragraph text equal `True`; bounded input/output `True/True`.

No preservation pair was inferred when names/counts did not support an exact or explicitly labelled positional pairing. A nonzero official score, dim1 result, or body-text match remains a narrow receipt, not proof of business correctness.
