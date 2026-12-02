# Demo2 Citation Review Queue Evidence

日期：2026-11-17  
状态：Ready for human review（不是自动语义正确性结论）

## 1. 审计后的下一步

Citation Audit 已将 66 条 weak anchor 和 7 条 unresolved 转为逐条人工核对队列。队列不把 token 命中自动升级为证据通过，所有记录初始状态均为 `needs_human`。

清单：`outputs/research/demo2-citation-review-queue-20261117.json`

## 2. 队列规模

| 优先级 | 数量 | 含义 |
| --- | ---: | --- |
| P0 | 7 | 没有可定位引用，必须先补来源定位 |
| P1 | 66 | 引用可定位但证据窗口不足，需核对字段和值 |
| 合计 | 73 | 当前不允许自动采用 |

按任务族：

| 任务族 | 待核对 |
| --- | ---: |
| `branch_summary` | 36 |
| `disjoint_sources` | 20 |
| `strong_dependency` | 17 |

## 3. 核对规则

- 财务来源：核对科目、客商、方向、期初、本期借贷和期末是否来自同一行；
- 入职来源：核对姓名、日期、岗位系列和特殊备注是否来自同一行；
- JD 来源：核对学历、沟通能力、加分项和福利是否覆盖完整要求；
- 强依赖任务：确认后一步确实使用了前一步的结构化口径；
- 分支汇总：确认每个分支都有独立来源和可回溯引用。

## 4. 当前状态

队列只证明问题已经被逐条拆开，不能证明任何记录业务正确。人工确认后需要回填 `accepted / rejected / ambiguous`、理由、source_ref 和证据位置，再计算 `evidence_precision`。

在 73 条队列记录完成核对前，不更新委派阈值，也不把 paired baseline 的质量差值写成最终收益。

