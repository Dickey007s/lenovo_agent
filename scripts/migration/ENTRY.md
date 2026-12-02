---
title: 办公 Agent · 迁移与汇报入口
subtitle: 2026 年 10 月 27 日工作区快照
template: doc
theme: shadcn
lang: zh
---

先看汇报和讲解视频，再启动系统。主包与私密配置包需要一起带到新电脑。

## A 今晚讲什么

| 材料 | 打开 |
| --- | --- |
| 最新主讲 PPT | [Demo2 图示美化版](docs/presentations/copilot-unified-20261026/exports/办公Agent-Demo2图示美化版-20261026.pptx) |
| 逐页讲稿 | [对齐当前 15 页的讲稿](docs/presentations/copilot-unified-20261026/speaker-script-migration.html) |
| 带配音、字幕与鼠标的完整教程 | [24 分钟系统讲解，可调倍速](docs/tutorials/system-walkthrough-20261026/index.html) |
| 快速案例展示 | [系统演示网页](docs/showcase/office-agent-20261024/index.html) |
| 系统方案、需求、流程及原则对比 | [交付文档，包括 Word 与 PDF](docs/deliverables/copilot-20261019/index.html) |

旧版 PPT 和 PDF 保留用于追溯。当前 PPT 是 15 页，比原 16 页稿少了第 4 页“统一工作台”；迁移版讲稿已按当前页码对齐。参考图片沿用原修订稿，放映时以 PPT 为准。

## B 系统怎么接着跑

1. 解压主包，进入 project 文件夹。
2. 安装 Node.js 22 和 uv。首次安装依赖需要联网。
3. 用 Setup.ps1 恢复私密配置并安装依赖。
4. 用 Start.ps1 启动系统，打开 http://localhost:3000/。

完整命令和给新电脑 Codex 的接手指令，都在 [接手说明](scripts/migration/HANDOFF.md)。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/migration/Setup.ps1 -PrivateZip "D:\OfficeAgent-PRIVATE-CONFIG-20261027.zip"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/migration/Start.ps1
```

API Key 只在单独的私密配置包中。该 ZIP 未加密，不要群发，不要上传 GitHub。安装完成后模型运行仍需联网，视频与 PPT 可以离线播放。

## C 看懂 Demo1 与 Demo2

| 想理解的问题 | 对齐材料 |
| --- | --- |
| Demo1 每个案例读了什么、执行了哪些模块 | [Demo1 全案例执行链路](docs/reports/demo1-all-cases-20261026/index.html) |
| Demo2 怎么分工，哪些是模型判断、哪些是代码控制 | [Demo2 执行链路](docs/reports/demo2-execution-20261026/index.html) |
| 主 Agent 与按需协作的当前设计 | [最新设计对齐](docs/reports/primary-design-alignment-20261026/index.html) |
| Demo3 还有哪些边界示例 | [示例说明](docs/reports/demo3-examples-20261026/index.html) |

## D 迁移范围

源码、测试、锁文件、示范资料和选定汇报材料已打包。没有复制旧电脑的虚拟环境、node_modules、完整 Git 历史和中间录制片段。

启动脚本使用内存状态。旧电脑当前运行的任务历史不会自动出现，需要在新电脑重新运行示例；已有视频、截图和报告仍然保留。

打包基线见 [版本信息](MIGRATION-BASE.json)。本地迁移测试结果见 [验证记录](MIGRATION-VALIDATION.json)。历史文档中缺失的旧附件列在 [历史链接清单](MIGRATION-HISTORICAL-LINKS.txt)，不作为本次主讲入口。
