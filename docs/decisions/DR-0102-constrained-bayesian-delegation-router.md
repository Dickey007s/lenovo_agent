# DR-0102：受约束 Bayesian 委派路由器

Date: 2026-11-16  
Status: Draft / Research-only  
Scope: Demo2 多 Agent 委派资格与收益学习。  
Non-goal: 本决策不改变当前 Runtime、公共 API、Worker 上限或外部动作权限。

## 决策草案

1. 不使用模型自由输出的单一委派总分作为准入依据。
2. 采用三层结构：确定性安全硬门、并行/隔离/复核收益向量、带不确定性的路线后验。
3. 后验模型优先采用 Bayesian hierarchical / Bayesian linear 形式，任务级反馈来自真实 Run 的质量、关键路径、成本、失败恢复和用户理解指标。
4. 数据不足时，路由只使用结构特征和保守硬门；后验不确定时回退单 Agent 或固定流程。
5. 数据足够后，将三条路线视为 constrained contextual bandit 的 arms，使用质量下限和安全约束控制探索。
6. 任何收益估计都不能绕过 `human_gate`、`side_effect`、来源范围、Owner/version/idempotency 和 Evidence Gate。

## 当前试验结论

2026-11-16 使用配置 Provider 对 7 个 Demo2 结构案例各重复 2 次，共 14 次路由特征调用。向量硬门在“是否进入多 Agent 候选”分类上达到 1.0 accuracy、1.0 precision、1.0 recall；模型自报路线精确匹配为 0.3571。随后在真实 Demo2 三份安全 Preview 上做了 2 次单 Agent/受限多 Agent 输出对照：两者结构化检查得分均为 0.7778，单 Agent 平均 4632 ms/1 次调用，多 Agent 平均 7704 ms/4 次调用；并发 Worker 阶段为 3404 ms，但汇总调用抵消了并行收益。又完成 3 次三路线对照（单主控/固定流程/受限多 Agent）：三者质量均为 0.7778，平均端到端耗时为 6187/7233/8023 ms，Worker 并发阶段为 3016 ms。该结果只支持“不要直接采信模型路线建议，并行收益必须扣除汇合成本”，不支持通用质量、时延或成本结论。
Manifest 第一轮小规模执行又覆盖了 5 个安全任务族的三路线各 1 次：计划 15 个路线运行，12 个结构化返回，3 个 JSON 解析失败；人工门、副作用、缺源和局部失败路径均采用确定性准入/恢复检查。该轮只用于发现结构化输出稳定性、引用落地和依赖字段问题，不升级为路线排名或通用收益证据。

随后补齐 `items`、`source_ref`、`source_quote`、`dependency_note` 的严格校验，并按同一 Manifest 每类重复 5 次：75 条 Provider 路由尝试中 13 条通过严格结构校验，62 条失败，消耗 68 次修复调用，其中 6 条在修复后通过。NFKC、空白折叠和常见标点归一化没有产生额外通过项。该结果支持把字段失败、引用定位和修复成本纳入路由账本，但不能做三路线收益排名；当前应先修正复杂任务的引用生成和 JSON 稳定性。

## 进入 Runtime 变更的门槛

2026-11-19 新增 [Manifest v2 离线验收](../evidence/DEMO2-MANIFEST-V2-OFFLINE-20261119.md)：用同一材料比较独立与依赖条件，验证规则交接、字段值证据及坏结果拒绝。P2 对 P1 用于隔离调度增量，P2 对 P0 用于评估整条路线。v2 候选标签未获独立确认，离线脚本结果不填入收益后验，不改变本决策 Draft 状态。

- 完成 P0 single_controller、P1 fixed_workflow、P2 bounded_delegate 同场对照；
- 记录质量下限、关键路径、调用成本、失败恢复和用户理解；
- 通过离线回放和不确定性分析；
- 同步 API、UI-server fact matrix、Decision、Scenario、Source 和 Evidence。

研究报告：[DEMO2-DELEGATION-ROUTER-ALGORITHM-AND-PILOT-20261116.md](../research/DEMO2-DELEGATION-ROUTER-ALGORITHM-AND-PILOT-20261116.md)。
