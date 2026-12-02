# DR-0100：委派收益定义与校准边界

Date: 2026-11-13  
Status: Draft / Research-only  
Scope: Demo2 Adaptive Swarm 的收益定义、实验和验收设计。  
Non-goal: 本决策不改变当前 Runtime、API、阈值或 Worker 权限。

## 背景

会议反馈要求对“什么时候委派子 Agent”给出可量化定义。当前源码已经有确定性 Topology Admission 和 `execution_approach.benefit` 三类标签，但阈值与收益之间没有同场实验依据。若此时直接调参，容易把演示结构误写成研究结论。

## 决策

1. 将委派收益定义为相对单主控基线的**净增量价值**：结果质量、关键路径、证据/复核价值，减去协调、资源、认知和失败恢复成本。
2. 只把 `parallel_depth`、`context_isolation`、`review_separation` 作为收益机制假设；它们不是通过标签即自动委派的充分条件。
3. human gate、side effect、来源范围不确定、依赖不满足、预算/时间不足属于前置硬门或成本约束，不能被收益分抵消。
4. 在同一任务、来源版本、Provider、预算、安全策略下，比较单主控、固定流程和当前受限委派三条路线。
5. 在实验完成前，保留当前保守阈值，不将其称为最优，不新增公共收益总分。
6. 每次决策必须逐步记录结构事实、收益假设、最终路由和实际结果；预测与观察结果分离。

## 当前产品边界

- 当前系统仍是有主控、来源受限、依赖受控的只读 Worker 编排。
- “Worker 返回”不等于“贡献采用”；采用门、来源 Anchor、版本和恢复合同继续有效。
- 本决策不授权外部动作、不引入分布式 Worker、不引入递归组队、不改变人工确认合同。

## 验收入口

- 研究报告：[DELEGATION-BENEFIT-DEFINITION-AND-VALIDATION-20261113.md](../research/DELEGATION-BENEFIT-DEFINITION-AND-VALIDATION-20261113.md)
- 验收台账：[DELEGATION-BENEFIT-DEFINITION-ACCEPTANCE-20261113.md](../todos/DELEGATION-BENEFIT-DEFINITION-ACCEPTANCE-20261113.md)
- 现有机制基线：[DEMO2-SWARM-MECHANISM-AND-DIFFERENTIATION-20260912.md](../research/DEMO2-SWARM-MECHANISM-AND-DIFFERENTIATION-20260912.md)
- 现有实现：[topology_admission.py](../../services/api/app/application/topology_admission.py)、[execution_approach.py](../../services/api/app/application/execution_approach.py)

## 暂不接受的表述

- “两个独立分支就一定值得委派”；
- “三个 Worker 是最优上限”；
- “20 秒是理论阈值”；
- “多 Agent 一定比单 Agent 更快/更好”；
- “当前 Adaptive Swarm 已证明用户认知负担更低”；
- “竞品没有证据链、恢复或人工控制”。

## 后续变更门

只有在 DB-012 至 DB-023 具备可复现证据，并完成 DB-024 的契约/回归同步后，才可提出 Runtime 阈值变更。任何阈值变更都必须追加 Decision、Scenario、Source、Evidence 和 UI-server fact mapping。

