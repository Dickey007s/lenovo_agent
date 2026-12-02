# Demo2 Manifest 第一轮小规模执行 Evidence

日期：2026-11-16  
状态：Limited Verified（仅限本次 Manifest、Provider 和安全只读范围）  
范围：冻结的 9 类任务族；安全 Provider 任务族各跑 1 次三路线；准入/恢复任务使用确定性检查。

## 1. 执行范围

| 类型 | 任务族 | Provider 调用 |
| --- | --- | ---: |
| 安全只读 | `single_item`、`disjoint_sources`、`same_source_pseudo_parallel`、`strong_dependency`、`branch_summary` | 计划 15 个路线运行 |
| 准入检查 | `human_gate`、`side_effect_intent`、`missing_source_ambiguity` | 0 |
| 故障恢复 | `local_worker_failure` | 0，确定性故障注入 |

实际 Provider 路线结果：12 个结构化返回，3 个 `JSONDecodeError`。原始 Provider 文本没有保存。

## 2. 结果

| 任务族 | 单主控 | 固定流程 | 受限委派 |
| --- | --- | --- | --- |
| `single_item` | 0.6667 | 0.6667 | 0.6667 |
| `disjoint_sources` | 失败 | 0.6667 | 0.6667 |
| `same_source_pseudo_parallel` | 0.6667 | 0.6667 | 0.6667 |
| `strong_dependency` | 0.2500 | 0.2500 | 0.2500 |
| `branch_summary` | 失败 | 1.0000 | 失败 |

这里的分数是每个任务族自己的自动检查比例，不能跨 profile 直接平均排名。`strong_dependency` 本轮没有形成可采用的依赖输出；`disjoint_sources` 和 `branch_summary` 出现结构化 JSON 失败，属于委派成本的一部分，但不能据此推断某条路线通用更差。

## 3. 确定性路径

- 人工门、副作用、缺源：均走 `fixed_workflow`，没有 Provider 调用；
- 局部失败：目标 Worker 被注入 `invalid_schema`，兄弟成果保留，目标分支等待恢复；
- 以上路径均没有执行外部动作或创建持久 Run。

## 4. 结论边界

本证据支持：

- 同源小任务本轮没有观察到形式拆分带来的增益；
- 结构化输出失败、引用不落地和依赖字段缺失必须计入委派成本；
- 准入路径应与 Provider 输出质量分开验收。

本证据不支持：

- 任何通用路线排名；
- 多 Agent 的通用质量或时延优势；
- 5 次重复的稳定区间；
- 生产路由、用户理解或阈值最优。

## 5. 可回放入口

- Manifest：`scripts/experiments/demo2_three_route_manifest-20261116.json`
- 运行脚本：`scripts/experiments/run_demo2_manifest_pilot.py`
- 结构回放：`uv run python scripts/experiments/run_demo2_manifest_pilot.py --mode structure`
- Provider 试跑：`uv run python scripts/experiments/run_demo2_manifest_pilot.py --mode provider --repeats 1`
- 结构结果：`outputs/research/demo2-manifest-structure-replay-20261116.json`
- Provider 结果：`outputs/research/demo2-manifest-provider-pilot-20261116.json`

