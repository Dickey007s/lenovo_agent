# DR-0118 批次只索引服务端已经列出的判断问题

沿用现有工作台和节点详情。在多任务批次顶端列出当前显示的 Run 中可以定位的判断门。每个入口绑定本批条目的 Run ID 和该 Run 的 node_id，标题读 workflow 原值。必须同时满足 kind=human_gate、status=waiting_human、actor=human、ref_kind=judgment 和非空 ref_id。按问题数，不按待办数或风险等级；用户没有新问题时不显示这个区域。

入口只在浏览器打开对应行、定位详情、移动键盘焦点。关闭返回原入口。后续列表投影不再支持判断的节点不能继续以旧问题显示。沿用图内节点入口，不创建 Decision、Run、审批、API 或新的调度器，不改其他行办理情况。由当前页面已收到的状态派生，不承诺服务端全局队列或实时完整性。[来源](../sources/DEMO2-BATCH-JUDGMENT-ENTRY-20261122.md) · [场景](../scenarios/SCENARIO-101-find-the-issued-judgment-in-a-batch.md) · [实测](../evidence/DEMO2-JUDGMENT-INDEX-20261122.md)。
