# Demo2 Paired Baseline V2 Evidence

日期：2026-11-17  
状态：Limited Verified（紧凑事实输出、服务端引用定位后的安全只读对照）

## 1. 设置

- 同一 Manifest：`demo2-three-route-v1-20261116`；
- 5 个安全任务族，每族 5 次；
- `single_controller` 为 paired baseline；
- 对照路线：`fixed_workflow`、`bounded_delegate`；
- Provider 只返回紧凑事实；引用由服务端生成；
- 不保存 Provider 原文，不执行外部动作。

## 2. 结果

| 指标 | 结果 |
| --- | ---: |
| Provider 路由尝试 | 75 |
| 结构化完成 | 75 |
| 结构化失败 | 0 |
| 完成率 | 100% |
| 修复调用 | 0 |
| 引用记录 | 293 |
| 通过路线质量均值 | 0.9556 |

| 路线 | 配对数 | 质量差值 | 端到端耗时差值 | 调用数差值 | 质量不劣比例 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `fixed_workflow` | 25 | -0.0300 | +2540 ms | +1.0000 | 88.00% |
| `bounded_delegate` | 25 | -0.0433 | +5055 ms | +2.0000 | 84.00% |

差值均为委派路线减去同一任务族、同一重复编号的 `single_controller`。

## 3. 解释边界

输出结构已经稳定，75/75 路由完成；但 229 条引用使用 `token_window`，其中 130 条被 Citation Audit 标为 weak anchor，另有 7 条 unresolved。质量差值仍是结构化检查差值，不能直接称为业务收益差值。

本轮不证明多 Agent 通用劣势、用户认知负担、生产 SLA 或最终委派阈值。下一步必须先通过证据精度和事实覆盖校准。

## 4. 结果文件

`outputs/research/demo2-manifest-paired-baseline-20261117-v2.json`

