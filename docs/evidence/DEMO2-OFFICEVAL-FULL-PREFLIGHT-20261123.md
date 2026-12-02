---
title: Demo 2 · OfficeVal 全量对照
subtitle: 100 道题与 220 份附件已经冻结，Agent 尚未开跑
lang: zh
---

## A 全量准备到了哪一步

```callout warn 尚无全量分数
单 Agent 和自适应多 Agent 均为 0/100 题已执行。当前没有我方分数，也没有提分结论。
```

| 项目 | 已核对的事实 |
|---|---|
| 中文题目 | 100/100 |
| 附件 | 220/220，509,269,527 字节。已对照官方哈希。 |
| 题目与附件关联 | 官方加载器可读取 100 题，声明附件无缺失。 |
| 官方运行器 | 固定源码版本。命令、配置和汇总测试共 25 项通过。 |
| 第 033 题 | 重验历史样本得 0/67、64/67、67/67。是工具验证，不是 Agent 成绩。 |

数据版本：`cd6ba6d8fb83b3fb551e24eebc20e1fb0bd154a5`。  
代码版本：`138be6858b0e52fec3c6abb944a95cd68fa3a272`。  
冻结清单：`outputs/officeval-full-20261123/inputs-verified-02.json`。

## B 论文已经做过什么

同用 Kimi K2.6，论文在 OfficeVal 对比了三种执行方式。

| 论文配置 | 总分 |
|---|---:|
| CoAct 纯代码 | 14.41 |
| CoAct GUI 与代码协作 | 13.77 |
| CoAct 纯 GUI | 0.78 |

混合配置比纯代码低 0.64 分。这个对照同时改变了工具使用方式。不能把差值归因于 Agent 数量。参见[原论文 §5.4 与图 9](https://arxiv.org/html/2607.27155v2#S5.SS4)。

## C 我方如何判断提分

1. 冻结题目、附件、模型、可用工具和验收器。
2. 先跑强单 Agent 的 100 题，每题一次。
3. 再跑自适应路线的同一批题，每题一次。
4. 保留每题首份提交，只在执行结束后运行验收器。

单 Agent 也能检索、写代码和自检。自适应路线只改变任务分工和上下文交接。先锁定路由规则，不按这批题的成绩改规则。

主指标：每题官方归一化分的配对差，按 100 题取平均。  
同时报告：可用性通过率、提分/持平/降分题数、配对置信区间。  
耗时和成本单列。官方工时权重不等于真人返工时长。

区分交不出成果和验收环境故障。前者按官方规则记零。后者单列并补验，不悄悄移出分母。

## D 开跑前还缺什么

本机未检出 Docker，也没有可用的 WSL 发行版。官方容器要求 Linux amd64。还要验证模型接口支持 Responses API。

官方有 6 道题须用 Windows Office COM 评分。已找到本机 Office 程序，尚未验证 COM，也未安装评分所需的 pywin32。先验证一个完整样例，再启动全量。

来源：[公开数据](https://huggingface.co/datasets/baidu-frontier-research/OmegaUse-OfficeVal/tree/cd6ba6d8fb83b3fb551e24eebc20e1fb0bd154a5) · [官方运行器](https://github.com/baidu-frontier-research/OmegaUse-OfficeVal/blob/138be6858b0e52fec3c6abb944a95cd68fa3a272/officeval_runner/README.md) · [官方验收器](https://github.com/baidu-frontier-research/OmegaUse-OfficeVal/blob/138be6858b0e52fec3c6abb944a95cd68fa3a272/README.md)
