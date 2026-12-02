---
title: Demo 2｜现成纪要直接进入待办确认
subtitle: 不重做摘要 · 原句可查 · 所选项才执行
template: doc
lang: zh
---

## A 新路径

```flow
粘贴纪要文本 -> 读取明确的待办段: 不调用模型
读取明确的待办段 -> 等待确认: 明确的只读项
读取明确的待办段 -> 只供核对: 人工 条件 取消 重复 未明确
等待确认 -> 既有只读执行: 只交已选指令
```

导入默认不勾选。查看候选能回到输入中的原句和行号。改过指令要重新勾选。确认后的按钮显示选中项数量，不把未纳入条目说成「全部执行」。

## B 实测边界

| 检查 | 观察结果 |
|---|---|
| 后端 | 98 项通过，含旧拆分和离线重放。模拟配置有凭据时，支持的已列清单仍不调用模型。 |
| 浏览器 | 4 项通过。桌面和手机均验证默认未选、原句行号、编辑后重选及一次真实 `/runs` POST。旧编号议题的条件项回归也通过。 |
| 请求范围 | 发送的只有已选且编辑过的指令。人工、条件项和逐字稿不进入 Run。使用本地模拟执行，不对外发送或修改原文件。 |

[桌面确认](../../outputs/playwright-listed-minutes-20261123-final/minutes-listed-actions-lis-4d1e1-a-fresh-selection-at-1440px-system-browser/listed-minute-confirmation.png) · [手机确认](../../outputs/playwright-listed-minutes-20261123-final/minutes-listed-actions-lis-28eba--a-fresh-selection-at-390px-system-browser/listed-minute-confirmation.png)

## C 暂未覆盖

测试按公开形态组装文本，未使用团队的真实腾讯会议导出。此路径识别明确的待办标题和简单列表，不承诺理解任意模板。检测到逐字稿就提示未做对账。原句位置只在当前确认任务页保留，不是执行层证据，也不保证刷新后恢复。

当前证明了可确认的只读交接。没有测到新纪要适配率、多 Agent 收益或真人返工。含可疑限制和明确更正却无法安全解释的条目仍留待人核对。[决策](../decisions/DR-0127-import-listed-meeting-actions.md) · [原始需求](../sources/USER-FEEDBACK-20261123-listed-meeting-actions.md)
