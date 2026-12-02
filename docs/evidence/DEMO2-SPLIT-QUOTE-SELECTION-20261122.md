---
title: 原句出现两次，默认启动哪一项？
subtitle: Demo2 图 10 · 纪要候选确认 · 手机与桌面
lang: zh
template: doc
---

## A 之前多勾了一项

上周讨论写“整理周五交付清单。”，会末决定写“整理 周五交付清单。”。模型引用了前一种写法。按拆分器容许的空白差异，它也可以是后一处。

旧界面只看返回的引文是否非空，第一项因而默认勾选。这不是说任务一定无效，而是系统没有足够依据替人选择出处。桌面浏览器先复现了这个失败。

## B 修复后如何确认

| 候选 | 现在看到什么 | 怎么办 |
| --- | --- | --- |
| 原句多处出现 | 保留文字，未勾选，显示“原句有多处” | 选择带上下文的具体行后可纳入，也可略过 |
| 原句只在一处出现 | 显示纪要原文，包括原来的空格 | 普通待办默认勾选，会议建议仍不自动采纳 |
| 撤回刚刚选定的出处 | 该项退出本次选择 | 其他候选不受影响 |

手机和桌面都验了完整操作：选会末那行、撤回、再确认仅剩的一项。确认前没有启动请求，确认后只发出被选中的归档核对指令。

## C 实跑与研究边界

另在本机工作台用真实拆分服务输入同一份纪要，未拦截响应。返回两条模型候选，页面第一项未选且不可直接勾选，第二项已选。此次浏览器观察到的 POST 只有拆分，没有创建任务。

浏览器回归用了固定拆分回执，以便每次都能测试同一处歧义。流程树和纪要入口共 22 项通过，TypeScript 检查通过。固定回执的启动测试只验请求范围，不验模型最终交稿。

这项改动发生在单个待办选择执行路线之前。它证明不必因为一条缺明确出处而拦住整批；不证明委派有收益，也不替使用者决定哪条安排有效。

[原始输入](../sources/DEMO2-SPLIT-QUOTE-SELECTION-20261122.md) · [场景与断言](../scenarios/SCENARIO-089-confirm-a-subset-of-meeting-todos.md) · [桌面截图](../../outputs/qa/minutes-model-repeat-green/workflow-tree-workflow-tre-c5e93-lect-an-execution-at-1440px-system-browser/model-repeat-withheld.png) · [手机截图](../../outputs/qa/minutes-model-repeat-green/workflow-tree-workflow-tre-d0587-elect-an-execution-at-390px-system-browser/model-repeat-withheld.png)
