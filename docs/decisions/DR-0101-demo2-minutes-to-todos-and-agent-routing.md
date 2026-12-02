# DR-0101：Demo2 会议纪要拆待办与单/多 Agent 路由

Date: 2026-11-16  
Status: Draft / Research-only  
Scope: Demo2 的会议纪要入口、待办对象和执行组织选择。  
Non-goal: 本决策不改变当前 Runtime、API、准入阈值或 Worker 权限。

## 背景

11 月 21 日页面增量：按单条待办的服务端事实展示路线；分工依据按需展开。原型示例展示工作分配，量化对照留在研究报告。[Scenario 与 Evidence](../evidence/DEMO2-PER-TODO-ROUTE-20261121.md)。不改变原研究决策状态。

Demo2 已能把会议纪要拆成多条待办，并在用户确认后启动多个独立 Run。会议反馈要求继续回答：拆出待办后，什么时候由一个 Agent 统一办理，什么时候才值得委派多个 Agent。

当前最容易误解的地方是：多条待办、多个 Task/Run 和多个 Agent 在页面上相邻出现，用户可能把它们理解成同一件事。需要把任务拆分、执行组织和权责控制分开。

## 决策草案

1. 会议纪要入口只负责提取候选待办，不负责决定 Agent 数量。
2. 每条待办必须保留可匹配的纪要原句；负责人、期限、依赖和来源不足时显式留空或标为不确定。
3. 用户确认/修改待办后，服务端才把待办编译为 WorkUnit/Branch；用户确认不等于授权外部动作。
4. 执行组织采用三路由：`single_controller`、`fixed_workflow`、`adaptive_readonly_workers`。
5. 默认选择最小组织：待办数量不能单独触发多 Agent。
6. `human_gate`、`side_effect`、来源边界不明、依赖未满足、版本/Owner 不一致属于硬门，不能被所谓收益抵消。
7. 受限多 Agent 只在至少一个收益机制有证据候选，且预期收益大于协调、资源、认知和失败恢复成本时进入；收益机制仅包括 `parallel_depth`、`context_isolation`、`review_separation`。
8. 在完成 P0/P1/P2 同场对照前，不把当前 2 分支、3 Worker、20 秒等规则写成理论最优阈值。

## 建议用户流程

```text
会议纪要
  -> 候选待办 + 原句依据
  -> 用户确认/修改
  -> 服务端编译工作包和依赖
  -> 硬门检查
  -> 单 Agent / 固定流程 / 受限多 Agent
  -> Evidence Gate 与统一结果
```

## 需要同步的合同

- `README.md`：Demo2 口径明确为“待办拆分”和“执行组织选择”两阶段。
- `docs/设计方案/`：图 9、图 10、图 11 的文案不能把待办数量写成 Agent 数量。
- `docs/contracts/UI_SERVER_FACT_MATRIX.md`：补充“路线预览”和“确认前无执行事实”。
- `docs/scenarios/SCENARIO-042-demo2-cross-functional-risk-brief.md`：加入单 Agent 和同源伪并行反例。
- `docs/research/DEMO2-MINUTES-TODOS-AND-AGENT-ROUTING-20261116.md`：作为研究输入和验收入口。
- `docs/todos/DELEGATION-BENEFIT-DEFINITION-ACCEPTANCE-20261113.md`：DB-040 至 DB-049。

## 暂不接受的表述

- “拆出 N 条待办就启动 N 个 Agent”；
- “多待办并行就是多 Agent 委派收益”；
- “当前 Demo2 已证明多 Agent 比单 Agent 更快或更好”；
- “模型提出 delegate 就代表服务端批准委派”；
- “Worker 返回就等于成果已采用”。

## 进入 Runtime 变更的门槛

只有在 DB-040 至 DB-048 完成评审，并有同一任务、来源、Provider、预算下的单主控/固定流程/受限委派对照证据后，才讨论修改公共字段、阈值或前台路由预览。任何行为变化仍需同步 Decision、Scenario、Source、Evidence 和 UI-server fact mapping。
