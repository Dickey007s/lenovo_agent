# 办公 Agent：另一台电脑接手说明

打包日期：2026-10-27。默认目标：Windows。源码来自当前工作区，而不是旧的 master 分支。

## 1. 先讲汇报，不必先装系统

- 主讲 PPT：`docs/presentations/copilot-unified-20261026/exports/办公Agent-Demo2图示美化版-20261026.pptx`。
- 对齐当前 15 页的讲稿：`docs/presentations/copilot-unified-20261026/speaker-script-migration.html`。原 16 页讲稿另外保留；当前 PPT 已去掉原第 4 页“统一工作台”，其后页码顺延。讲稿参考图片沿用原修订稿，放映画面以当前 PPT 为准。
- 完整讲解视频：`docs/tutorials/system-walkthrough-20261026/index.html`。约 24 分 29 秒，有配音、字幕、鼠标和倍速。
- 快速案例展示：`docs/showcase/office-agent-20261024/index.html`。
- 系统方案、场景需求、流程、原则实践对比及 Word/PDF：`docs/deliverables/copilot-20261019/index.html`。
- Demo1 执行链路：`docs/reports/demo1-all-cases-20261026/index.html`。
- Demo2 执行链路：`docs/reports/demo2-execution-20261026/index.html`。
- 新分工设计对齐：`docs/reports/primary-design-alignment-20261026/index.html`。

PPT 中的图片已经内嵌。网页必须连同目录中的图片、视频一起搬迁，不要只拿 index.html。旧版 PPT/PDF 保留供追溯，不能把旧 PDF 当作最新美化版的逐页导出。

## 2. 安装与启动

两份 ZIP 都放到新电脑。先把主包解压到可写目录，例如 `D:\OfficeAgent`，进入其中的 `project` 文件夹。另一份 `OfficeAgent-PRIVATE-CONFIG-20261027.zip` 含项目 API Key，是未加密的私密文件，只走可信渠道，禁止上传 GitHub 或群发。

安装 Node.js 22 和 uv，并重新打开 PowerShell。首次安装依赖需要联网；模型执行需要能访问配置中的模型接口。视频、PPT、静态文档可离线看。

在 project 目录执行，替换私密包路径为实际位置：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/migration/Setup.ps1 -PrivateZip "D:\OfficeAgent-PRIVATE-CONFIG-20261027.zip"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/migration/Start.ps1
```

打开 `http://localhost:3000/`。端口被占用时，不要停止别人的服务，换端口：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/migration/Start.ps1 -WebPort 3030 -ApiPort 8030
```

Setup 会按锁文件安装 Python 3.12 和项目依赖、安装前端依赖，不复制旧电脑的 node_modules 或虚拟环境。私密恢复脚本遇到已有配置会停止，避免覆盖新电脑的设置。已恢复过配置时，重新运行 Setup 不要再传 PrivateZip。

Start 使用内存状态模式，避免依赖旧电脑的 PostgreSQL 地址。重启会清空当前任务历史；不会删除示范文件、报告或视频。运行日志和当前进程编号在 `.runtime/migration-时间/`。关闭服务请根据该目录的 processes.json 核对所属进程，不要批量杀死所有 Python/Node。

## 3. 给新电脑 Codex 的任务

把下面这段直接发给新电脑的 Codex：

> 这是办公 Agent 的迁移快照。请先读 scripts/migration/HANDOFF.md、MIGRATION-BASE.json、README.md 和 AGENTS.md，再核对当前代码。按 scripts/migration/Setup.ps1 和 Start.ps1 恢复项目。私密配置包已随迁移提供，不要输出密钥，不要将 .env、私密包或 private-keys 提交到 Git。先验证前后端和工作区示例文件能打开，再和我确认后开始调用模型跑示例。汇报用当前 15 页 Demo2图示美化版 PPT 与 speaker-script-migration.html，重点解释 Demo1 的证据与人机分工、Demo2 的主 Agent 持续推进和必要时协作。不要把历史三人协作记录说成当前策略必定扩编，也不要把 Demo3 的固定规则演示说成已执行外部动作。

本包是工作区文件快照，不含完整 `.git` 历史。基线分支是 `codex/demo123-integration`，提交号记录在 MIGRATION-BASE.json。若需继续版本管理，另行克隆远程并切到该分支，再比较快照；不要对已有修改直接 reset 或覆盖。汇报材料和迁移助手中有未提交文件，不能仅靠 Git clone 找回全部材料。

## 4. 保留了什么，哪些要重新准备

| 项目 | 迁移方式 |
| --- | --- |
| 前后端源码、测试、锁文件 | 主包保留当前文件 |
| Demo 工作区资料 | 主包保留批准的本地数据及清单 |
| 最新 PPT、讲稿、教程、交付 Word/PDF | 主包保留，主要页面的本机链接改为相对链接 |
| 模型接口地址、模型名、API Key | 私密配置包，恢复到项目 .env |
| 当前运行中的任务历史 | 不随内存进程搬迁；在新电脑重新运行示例 |
| Python/Node 依赖、浏览器驱动 | 新电脑安装，不带旧缓存 |
| PPT/视频重新生成工具 | 脚本可参考，部分依赖原电脑的字体、语音、ffmpeg、Codex 库；不等于开箱可重录 |

材料中的历史验证日期与边界保留原意。已有录屏可以用于讲解，但不代表迁移后已经调用模型复跑。运行检查结果见包内 MIGRATION-VALIDATION.json。
