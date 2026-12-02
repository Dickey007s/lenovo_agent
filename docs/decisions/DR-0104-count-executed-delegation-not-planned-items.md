# DR-0104 · 工作项不等于子 Agent

来源：会议 A2/A3 要求每条待办独立判定委派并能解释收益；[DR-0096](DR-0096-single-agent-result-driven-delegation.md)允许单主控复用工作项台账，[DR-0097](DR-0097-primary-agent-and-bounded-skills.md)区分执行方法和委派。在真实纪要复验中，六次单主控执行均被旧流程投影计为两名 Agent。修正展示口径，不更改拓扑准入或推荐阈值。

工作项数量、依赖深度、模型调用次数都不是子 Agent 数量。当前 Run 的委派数仅统计委派准入下有实际调用回执的不同 worker_run_id。若由单主控追加工作，只统计已获准新增分支的受调工作，不追认主控为子 Agent。未调用、仅规划或仿真不能填充真实委派数量。投影统计的不是独立模型身份、同时在线人数或质量收益；跨 Run 合并沿用历史峰值口径。

附带的质量改进：Analyst 被明确要求把摘录正文限定在用户所列字段；引用定位的上下文另计。这是提示约束，不是字段级访问控制或输出保证。会议纪要拆分显示服务端 method；未识别的 method 不标为模型拆分。

场景：[SCENARIO-087](../scenarios/SCENARIO-087-confirm-minutes-and-audit-real-delegation.md)。证据：[现场复验](../evidence/DEMO2-LIVE-MINUTES-AND-DELEGATION-20261121.md)。
