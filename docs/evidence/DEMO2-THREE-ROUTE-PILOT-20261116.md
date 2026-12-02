# Demo2 三路线只读对照 Evidence

日期：2026-11-16  
状态：Limited Verified（仅限本次固定输入、Provider 和自动检查范围）  
范围：同一组三个真实 Demo2 安全 Preview，比较单主控、固定流程和受限多 Agent。

## 1. 实验配置

| 项目 | 设置 |
| --- | --- |
| 输入 | 岗位 JD、2026 往来明细目标行、入职时间表吴嘉木行 |
| Provider | 仓库当前 `.env` 配置的模型 |
| 路线 | 单主控 1 次调用；固定流程 3 次顺序调用；受限多 Agent 3 次并发 Worker + 1 次 reducer |
| 重复 | 每条路线 3 次 |
| 输出 | 仅保留结构化检查、调用数和耗时；不保存 Provider 原文 |
| 副作用 | 无文件写入、无外部动作、无持久 Run |

## 2. 结果

| 指标 | 单主控 | 固定流程 | 受限多 Agent |
| --- | ---: | ---: | ---: |
| 结构化检查平均得分 | 0.7778 | 0.7778 | 0.7778 |
| 平均调用数 | 1 | 3 | 4 |
| 平均端到端耗时 | 6187 ms | 7233 ms | 8023 ms |
| Worker 并发阶段 | — | — | 3016 ms |

三次重复的端到端耗时如下：

| 重复 | 单主控 | 固定流程 | 受限多 Agent |
| --- | ---: | ---: | ---: |
| 1 | 5017 ms | 7475 ms | 7512 ms |
| 2 | 4326 ms | 6800 ms | 9391 ms |
| 3 | 9218 ms | 7423 ms | 7167 ms |

## 3. 结论边界

本证据支持：

- 当前三项小粒度待办中，并发 Worker 阶段较短，但汇合成本使端到端没有超过单主控；
- 三条路线的自动结构化检查没有观察到质量差异；
- Demo2 路由不能仅按来源数量或待办数量触发多 Agent。

本证据不支持：

- 通用办公任务质量提升；
- 用户认知负担下降；
- 生产环境 SLA、长期费用或阈值最优；
- 受限多 Agent 已经适合所有跨来源任务。

## 4. 可回放入口

- 实验脚本：`scripts/experiments/demo2_three_route_pilot.py`
- 结构化结果：`outputs/research/demo2-three-route-pilot-20261116.json`
- 运行命令：`uv run python scripts/experiments/demo2_three_route_pilot.py`
- 回归：`uv run pytest tests/unit/test_minutes_splitter.py tests/unit/test_demo2_runtime.py -q`（28 passed）
- 静态检查：`uv run ruff check scripts/experiments/demo2_three_route_pilot.py`（passed）

