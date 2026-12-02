# Demo2 准入规则的验证范围

本轮用例验证三件不同的事：浏览器能看到理由；运行时记下了改判；它们都不能证明委派更有效。

| 路径 | 实际验证 |
|---|---|
| T01 | Playwright 的 compact work item 用例在 390px 和 1440px 打开“分工依据”，检查编号并截图。 |
| T01 → T11 | 受控模型响应被采用并追加核对时才登记；不是线上用户实验。 |
| T10 → T12 | 用户选择单主控时保留首次准入原因；不是 Worker 调用回执。 |

前端 TypeScript 检查通过。四组聚焦 Python 测试共 53 项通过；五组相关回归共 30 项通过。浏览器没有覆盖所有编号。显式传入的空映射、缺分组、空白或 null 不作有效分组；这不是新的收益门槛。

[规则定义](../decisions/DR-0114-auditable-topology-rule-trail.md) · [委派效果另计](../research/DEMO2-DELEGATION-VERDICT-20261122.md)
