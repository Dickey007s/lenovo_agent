# CR-01：冻结初稿，针对一个约束做配对修复

[运行前协议](DEMO2-OFFICEVAL-CONSTRAINT-REPAIR-PROTOCOL-20261124.md) · [运行清单与脚本指纹](../../outputs/officeval-cr01-20261124/manifest.json)。B 不修、T 工具、S 历史作者、I 隔离助手。每个交件由同一版本的官方评分器独立打分。

|题号|路线|初稿有失败项|提案顺序|最终文件状态|官方分 /100|
|---|---|---|---|---|---:|
|024|B|否|无|submitted|41.67|
|024|T|否|无|submitted|41.67|
|024|S|否|无|submitted|41.67|
|024|I|否|无|submitted|41.67|
|033|B|是|无|submitted|17.91|
|033|T|是|通过|submitted|17.91|
|033|S|是|未采用 → 未采用|submitted|17.91|
|033|I|是|未采用 → 未采用|submitted|17.91|
|041|B|是|无|submitted|38.46|
|041|T|是|通过|submitted|42.31|
|041|S|是|未采用 → 通过|submitted|42.31|
|041|I|是|未采用 → 未采用|submitted|38.46|

|路线|评分题|采用修订|均分|工时加权分|价格加权分|新增用量回执|命中/未命中/输出 token|估价（元）|
|---|---:|---:|---:|---:|---:|---:|---|---:|
|B|3/3|0|32.68|30.19|33.45|0|0/0/0|0.0000|
|T|3/3|2|33.96|31.11|34.84|0|0/0/0|0.0000|
|S|3/3|1|33.96|31.11|34.84|4|55808/26126/981|0.1392|
|I|3/3|0|32.68|30.19|33.45|4|0/3139/490|0.0207|

## 冻结初稿的检查结果

- 024：`{"eligible": true, "checks": {"all_tables_centered": true}, "detail": {"body_tables": 18, "centered_before": 18}}`
- 033：`{"eligible": true, "checks": {"exact_retail_subset_scaled": false}, "detail": {"scope": "Explicit retail headers; only rows with a matching first column and exact original precision. Table/row/column are one-based; skips count rows or cells.", "tested": 48, "skipped": 481, "membership": "4e11fe18132d459f3008cab8427c9ef359954fc32c1163cffc8ce7e819645ecf", "mismatches_before": 48, "examples": [{"table": 28, "row": 2, "column": 4, "source": "37830", "observed": "37830", "required": "41613"}, {"table": 28, "row": 3, "column": 4, "source": "29720", "observed": "29720", "required": "32692"}, {"table": 29, "row": 2, "column": 3, "source": "3870", "observed": "3870", "required": "4257"}, {"table": 33, "row": 2, "column": 10, "source": "14610", "observed": "14610", "required": "16071"}]}}`
- 041：`{"eligible": true, "checks": {"contents_slide_second": false, "other_slides_in_source_order": true}, "detail": {"source_position": 6, "candidate_position_before": 6, "slide_count": 23}}`

## 如何复核

使用 Linux 运行 officeval_constraint_repair.py 加一个全新输出目录；对 B/T/S/I 各用 Windows 官方环境运行 officeval_score_lab.py，再用 officeval_constraint_record.py 核对哈希并生成本表。每项实验均保留 method/、manifest.json、各方法的 repair.json、每次 proposal 及 grader/ 回执。

冻结模型：deepseek-v4-pro；OfficeVal 数据修订：cd6ba6d8fb83b3fb551e24eebc20e1fb0bd154a5。估价沿用实验统一折算（每百万命中/未命中/输出为 0.15/4.5/13.5 元），不含既有草稿和开发适配器的人工，不是实际账单。加权分不是节省的人工时间。三道开发题特意挑选，不代表总体；已通过的原件留在面板，不算修复成功。
