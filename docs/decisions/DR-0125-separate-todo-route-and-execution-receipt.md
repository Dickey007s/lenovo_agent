# DR-0125：待办卡分开显示分工、调用和采用

场景：[SCENARIO-107](../scenarios/SCENARIO-107-read-todo-plans-receipts-and-stops.md)。来源：[会议 A2/A3 的证据与验收要求](../todos/MEETING-REVIEW-GATES-20261122.md)。证据：[真实回执核对](../evidence/DEMO2-RECEIPTS-READBACK-20261122.md)。

短结果区原先以一句话在“可委派”“实际调用”和“固定路线”之间切换；采用数量要另开长指令才能看到。保留进度和成果布局，在待办卡固定用两个短字段展示不同事实：

| 字段 | 事实来源 | 不允许推断 |
|---|---|---|
| 分工 | `topology_admission.mode`，或已采纳新增工作的 `adaptive_reviews` | 准入等于已派工；新增工作等于新 Agent 已调用 |
| 回执 | 模拟标志、最新明确的范围阻断、`worker_runs.model_called/output_used` 或 `analysis_receipt` | 工作回执条数是人数；调用等于采用或初稿达到业务标准 |
| 暂无调用时的进展 | `work_units.state=reserved/running` | 预留等于运行；等待时已有新调用 |
| 原因 | 分工依据照旧显示 `rule_trail/reasons`；停在范围、原文定位或结构时从已有 Snapshot 事实投影 | 只有通用暂停就一定需要人决定；存在原文位置就证明业务结论 |

流程图人数及委派计数沿用 DR-0104，未从工作回执反推。只有现有事实支撑停点时才显示具体原因；无任何回执时显示“尚无分析调用回执”。不新增调度、权限、置信度、调用、后端字段或 API。

真实会议补验：Run 已 `completed` 但待办原有的 `todoSummary.complete` 不成立时，待办卡内的终态流程用中性样式显示“执行已结束 · 尚未完成交付”，不把已结束的 `deliver` 节点渲染成已交付。其他页和原 Snapshot 不变。[真实回包与界面对照](../evidence/DEMO2-PUBLIC-MINUTES-ROUNDTRIP-20261122.md)。
