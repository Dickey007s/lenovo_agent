# Demo2 Paired Baseline V3 Evidence

日期：2026-11-17  
状态：Limited Verified（context-window 引用定位器版本）

## 1. 结果

同一 Manifest、5 个安全任务族、每类 5 次，Provider 路由尝试 75 条，75 条完成，完成率 100%。

| 路线 | 配对数 | 质量差值 | 耗时差值 | 调用数差值 | 质量不劣比例 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `fixed_workflow` | 25 | -0.0400 | +2170 ms | +1.0000 | 84.00% |
| `bounded_delegate` | 25 | -0.0400 | +3839 ms | +2.0000 | 84.00% |

差值均为委派路线减去同一任务族、同一重复编号的 `single_controller`。

## 2. 边界

本轮只证明输出稳定和配对差值可计算。Citation Audit 显示 208 条 context window 的事实覆盖均值为 0.6696，仍需人工精度校准。因此差值不能直接写成业务收益或最终委派策略。

结果：`outputs/research/demo2-manifest-paired-baseline-20261117-v3.json`

