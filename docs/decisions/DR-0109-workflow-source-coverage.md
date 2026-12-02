# DR-0109：流程节点区分计划资料与来源覆盖

会议 A3 要求能在节点查到做了什么、根据什么。工作项的 objective 是目标，input_file_refs 是获准使用的范围，两者都不是执行收据。公开图在 work_unit 上增加可选读取的 source_coverage，只在本项计划内按文件标识对照该分支的 verified_file_refs 与 missing_file_refs。输出安全显示名与 planned / covered / outstanding；两者均有时保守展示 outstanding。无标记仅说列入计划，不推断已读或执行失败。

执行回执以 branch_id 匹配并按 worker_run_id 去重。结果采用须同时有 adopted 与 output_used。回执数不是模型调用次数，也不是 Agent 数。普通单主控未记录这种回执时不显示计数，不宣称未运行。

紧凑图先展示来源和接管时点，其他分级依据按需展开；待核对项不藏入“其余资料”。旧图缺新字段只显示计划范围。该变化不重算引用、改变调度或修改历史记录。[场景](../scenarios/SCENARIO-092-inspect-workflow-source-coverage.md) · [验证](../evidence/DEMO2-NODE-SOURCE-COVERAGE-20261121.md)。
