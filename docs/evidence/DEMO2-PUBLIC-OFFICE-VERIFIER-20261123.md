---
title: Demo 2｜让公开办公 Benchmark 检查交付物
subtitle: OmegaUse-OfficeVal 原题实跑 · 不用摘要分衡量执行
template: doc
lang: zh
---

## A 原题和官方验收

本轮选 [OmegaUse-OfficeVal 的原题 033](https://github.com/baidu-frontier-research/OmegaUse-OfficeVal/blob/138be6858b0e52fec3c6abb944a95cd68fa3a272/data/tasks/officeval_033.json)。任务是把 Word 价目册中的零售价乘以 1.1，保留原格式，并交可编辑 Word。不使用自编任务或自定分数。运行上游原版 [033 验收器](https://github.com/baidu-frontier-research/OmegaUse-OfficeVal/blob/138be6858b0e52fec3c6abb944a95cd68fa3a272/verifiers/officeval_033_verifier.py)。

| 送进同一个验收器的文件 | 官方得分 | 怎么解读 |
|---|---:|---|
| 原文件不改 | 0 / 67 | 文件可编辑，但未办任务。是负对照，不是另一位 Agent 的分数。 |
| 本地工具第一稿，保留精确小数 | 64 / 67 | 修改了 1,435 处零售价。验收器只扣了取整要求。 |
| 根据验收反馈，按元四舍五入 | 67 / 67 | 已知题上的复评，不能写成首次得分或新任务泛化。 |

另查了两份结果的 DOCX 包：除正文之外的 140 个条目字节不变。正文只改了 1,435 个原生文本节点。原输入哈希不变。没有用截图替代 Word，没有调用模型。这个实验只证明外部验收能检查交付结果，不是 Demo 2 端到端成绩。

[第一稿评分](../../outputs/officeval-033-20261123/tool-output-score.json) · [取整后评分](../../outputs/officeval-033-20261123/tool-output-rounded-score.json) · [可编辑结果](../../outputs/officeval-033-20261123/tool-output-rounded/零售价目册-整数版.docx) · [执行脚本](../../scripts/experiments/officeval_retail_workbook_docx.py)

## B 主实验选什么题

| Benchmark | 用在 Demo 2 哪一段 | 验什么 |
|---|---|---|
| [OmegaUse-OfficeVal](https://arxiv.org/abs/2607.27155) | 单文件强基线及不同类型办公工件。 | 官方代码核对原生内容与格式。发布的人工工时不是返工实测。 |
| [EvoCowork](https://arxiv.org/html/2610.14828#S3) | 跨文件、多来源交付的主场。优先选可执行验收器的原题。 | 用原 rubric 验 Word、表格等成果是否一致。 |
| [WorkArena++](https://proceedings.neurips.cc/paper_files/paper/2024/file/0b82662b6c32e887bb252a74d8cb2d5e-Paper-Datasets_and_Benchmarks_Track.pdf) | 以后若测工单、库存等系统状态，再单开环境。 | 核查系统状态，不能拿截图或模型自报当完成。 |

下一题可用 EvoCowork [应付账款控制包原题](https://github.com/DeepThinkingZhouLiu/cowork-evolution-benchmark/tree/73985b35da686daa03e4fbf5996e21abeb6000c7/tasks/cross_office/automationbench-4001-ap-invoice-control-package)。它从邮件、表格和聊天记录交叉取证，交可编辑 Excel、Word 和未发送邮件草稿。官方验收检查跨文件一致、公式、权限和渲染。本轮只核查任务包和验收入口，未运行此题。官方渲染需要 LibreOffice；本机未查到其可执行文件，不能把渲染标成通过。

## C 怎样算多 Agent 收益

冻结公开原题、原附件和官方验收版本。强单主控可用同样的本地文档工具；另跑固定分工和自适应分工。只提交产物给验收器，模型看不到官方答案或判分程序。

主指标是**每个任务首次提交的官方得分差**；另报官方可用性门、严重错误与未交付。原题未把得分定义成二元通过时，不临时加一个通过线。单文件工具题保留作负对照，不声称多 Agent 擅长它。人是否省工，另对公开任务的实际产物盲测。

复现锚点：上游 `138be6858b0e52fec3c6abb944a95cd68fa3a272`，原 DOCX SHA-256 `8511f025397f248ef8345b22e79390df010921f13e757838a34f936b8e37d035`。本轮不改产品运行时。
