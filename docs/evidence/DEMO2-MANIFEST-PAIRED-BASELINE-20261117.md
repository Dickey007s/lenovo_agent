# Demo2 单主控与两条委派路线 Paired Baseline Evidence

日期：2026-11-17  
状态：Limited Verified（输出稳定化后的安全只读对照，不是通用收益证明）

## 1. 前置修复

复杂任务不再要求 Provider 复制 `source_quote`。Provider 只返回紧凑的 `items`、`facts`、`source_ref` 和 `dependency_note`；引用由服务端从冻结资料中生成：优先使用事实的 exact substring，找不到时使用来源中的可定位 token，并单独记录 `exact_fact`、`token_window` 或 `unresolved`。

这一步把“事实抽取”和“证据定位”分开，避免长引用把 JSON 截断。稳定性预跑已达到 15/15 条 Provider 路由结构化完成。

## 2. 对照设置

- 同一 Manifest：`demo2-three-route-v1-20261116`；
- 5 个安全任务族，每族 5 次；
- `single_controller` 作为 paired baseline；
- 对照路线：`fixed_workflow`、`bounded_delegate`；
- 同一来源版本、Provider、温度、输出契约和修复策略；
- 不执行外部动作，不保存 Provider 原文。

## 3. 总体结果

| 指标 | 结果 |
| --- | ---: |
| Provider 路由尝试 | 75 |
| 结构化完成 | 74 |
| 结构化失败 | 1 |
| 完成率 | 98.67% |
| 修复调用 | 2 |
| 修复后通过 | 1 |
| 通过路线质量均值 | 0.9527 |

唯一失败是第 3 次 `branch_summary / single_controller` 的 `source_ref` 输出错误。未把失败路线填入平均值。

## 4. Paired baseline

差值定义为：委派路线减去同一任务族、同一重复编号的 `single_controller`。

| 路线 | 配对数 | 质量差值 | 端到端耗时差值 | 调用数差值 | 质量不劣比例 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `fixed_workflow` | 24 | -0.0104 | +2154 ms | +0.9583 | 95.83% |
| `bounded_delegate` | 24 | -0.0104 | +4402 ms | +1.9583 | 95.83% |

按任务族观察：

| 任务族 | 固定流程质量/耗时差值 | 受限委派质量/耗时差值 |
| --- | --- | --- |
| `single_item` | 0 / -244 ms | 0 / +2142 ms |
| `disjoint_sources` | 0 / +1243 ms | 0 / +1979 ms |
| `same_source_pseudo_parallel` | 0 / -80 ms | 0 / +2496 ms |
| `strong_dependency` | -0.05 / +2904 ms | -0.05 / +4058 ms |
| `branch_summary` | 0 / +8143 ms | 0 / +13068 ms |

## 5. 结论边界

本轮支持：输出组织优化显著降低了结构化失败；在这组小样本中，两条委派路线没有显示质量增益，且平均端到端耗时和调用数增加。

本轮不支持：通用多 Agent 劣势、用户认知负担结论、生产 SLA 或最终委派阈值。引用中有 220 次 `token_window`，它证明可定位，不等于完整语义证据；还需要人工核对引用精度。

下一步应把人工核对的证据精度、关键路径、Token、汇合成本和恢复代价加入 paired 评分，再用 bootstrap 或 Bayesian 后验判断净收益下置信界。

## 6. 结果文件

`outputs/research/demo2-manifest-paired-baseline-20261117.json`

