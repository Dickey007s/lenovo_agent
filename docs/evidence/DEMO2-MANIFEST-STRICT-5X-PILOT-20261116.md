# Demo2 Manifest 严格结构化输出与 5 次重复 Evidence

> 本文件记录旧的 Provider 直接生成 source_quote 方案。后续已改为 Provider 紧凑事实 + 服务端引用定位，当前 paired baseline 以 `DEMO2-MANIFEST-PAIRED-BASELINE-20261117.md` 为准。

日期：2026-11-16  
状态：Limited Verified（仅限本次严格输出契约、Manifest、Provider 和安全只读范围）

## 1. 本轮变更

`run_demo2_manifest_pilot.py` 在采用 Provider 结果前增加严格校验：

- 顶层只能有 `items`；
- 每个 item 只能有 `id`、`facts`、`source_ref`、`source_quote`、`dependency_note`；
- `facts` 必须是非空字符串数组；
- `source_ref` 必须属于当前资料范围；
- `source_quote` 必须是输入资料中的连续短引文，不超过 120 个字符，并能在本次输入上下文中定位；
- 依赖字段必须存在且为字符串；
- 首次失败后最多追加一次同输入修复调用，仍失败则保留失败事实。

执行命令：

```text
uv run python scripts/experiments/run_demo2_manifest_pilot.py --mode provider --repeats 5 --repair
```

## 2. 运行范围

- 同一 Manifest：`demo2-three-route-v1-20261116`；
- 5 个安全 Provider 任务族；
- 3 条路线：`single_controller`、`fixed_workflow`、`bounded_delegate`；
- 每个任务族重复 5 次；
- 人工门、副作用、缺源和局部失败仍走确定性路径；
- 不保存 Provider 原文，不执行外部动作。

## 3. 结果

| 指标 | 结果 |
| --- | ---: |
| 安全 Provider 路由尝试 | 75 |
| 结构化结果通过 | 13 |
| 严格校验后失败 | 62 |
| 修复调用总数 | 68 |
| 修复后成功的路线 | 6 |
| Provider 返回质量均值 | 0.9615 |
| 返回路线平均耗时 | 6011 ms |
| 引用匹配方式 | 32 次 exact，0 次 normalized_unique |

失败主要来自 `source_quote` 未能逐字定位、JSON 解析失败和空 `items`。这说明当前 Provider 输出契约仍未达到稳定可比较的程度。

| 任务族 | 单主控 | 固定流程 | 受限委派 |
| --- | --- | --- | --- |
| `single_item` | 5/5，均值 1.0000 | 2/5，均值 1.0000 | 4/5，均值 1.0000 |
| `disjoint_sources` | 0/5 | 0/5 | 0/5 |
| `same_source_pseudo_parallel` | 0/5 | 1/5，均值 1.0000 | 0/5 |
| `strong_dependency` | 1/5，均值 0.5000 | 0/5 | 0/5 |
| `branch_summary` | 0/5 | 0/5 | 0/5 |

分子表示通过严格结构校验并进入质量检查的次数，分母为该任务族的 5 次重复。缺少结构化结果的路线不能用均值填补。

## 4. 结论边界

本轮证明了：严格字段、来源范围、短引文长度、引用定位和依赖字段已经进入采用前校验；同一 Manifest 已完成每类 5 次重复；失败和修复成本可审计。NFKC、空白折叠和常见中英文标点归一化本轮没有产生额外通过项。

本轮不证明：多 Agent 路线收益、质量优越、生产 JSON 成功率、稳定 SLA 或用户认知收益。由于 62/75 个 Provider 路由未通过严格契约，本轮不能做三路线排名。

下一步应保留当前保守规则：先 exact，再做 NFKC、空白折叠和常见标点归一化，且只接受唯一匹配；不要接受语义改写、长整段复制或多位置模糊匹配。当前主要问题已从格式差异收敛为 Provider 在复杂任务中的引用生成和 JSON 稳定性。

## 5. 结果文件

`outputs/research/demo2-manifest-provider-pilot-strict-5x-20261116.json`

