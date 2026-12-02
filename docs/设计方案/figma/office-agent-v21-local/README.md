# 办公 Agent 本地高保真 Figma 原型包（v4.0 旗舰视觉版 · 16 屏对齐最新真实前端）

本目录是针对 11 月 21 日旧版极简文字卡片与 v3.0 线框版的**旗舰级高保真三栏工作台 v4.0 正式交付版**（Apple HIG × Linear × 企业级 AI 工作台视觉体系：瓷白画布 `#F4F6FB`、多层柔和投影卡片、蓝紫渐变主按钮、自定义 SVG 图标、Demo 2 `C-MAV v2.1` 3-Agent 异质并行 SVG 贝塞尔合流拓扑与迷你差分预览、Demo 3 Risk Lens `L0–L5` 风险光谱条与五点严重度指示器、真 iPhone 16 Pro 灵动岛移动端三连屏），覆盖三场景 **16 张高保真界面**，**完全不消耗云端 Figma MCP 额度**，并已导出可直接审阅的 16 页高清 PDF（7.58 MB）与 16 张高清 PNG 切图。

---

## 0. 已导出的离线成品（直接审阅 / 插入汇报）

- **整套 16 屏高清 PDF**：[exports/办公Agent_Figma高保真交互原型_v3.0.pdf](exports/办公Agent_Figma高保真交互原型_v3.0.pdf)（16 页，5.08 MB）
- **16 张单屏高清 PNG 切图**：`exports/png/01_fig4_entry.png` – `16_fig_guide.png`
- **一键重新导出脚本**（同时导出 Figma 16 PNG + PDF 与手册/案例库 PDF）：`node scripts/design/export_deliverables_pdf_png.cjs`

---

## 1. 本地直接交互预览（无需 Figma 账号）

直接用浏览器打开 [review.html](review.html)（附加 `?export=1` 可进入无边框全屏导出视图）：
- 左侧导览栏与真实前端完全一致（`办公 Agent` · `Demo 1 · 单任务协作` / `Demo 2 · 自适应执行` / `Demo 3 · 人机共驾` + `演示模式 · 关闭 · 调用真实模型` + `共享资料库 · 97 份文件 · 原件只读` + `历史记录 / 完整能力记录`）。
- Demo 2 完整覆盖 `[真实文档实战 | 会议待办]` 双标签、7 题 OmegaUse-OfficeVal 任务卡与 **3-Agent 并行视觉拓扑**（Worker A 保真优先 `Y_A` + Worker B 完备优先 `Y_B` `⇉` Deep OOXML Semantic Diff `→` Agent 3 Diff-Guided Visual Judge + 7 步模块剖析）。
- 支持 1440px 桌面端与 390px 移动端视口预览，也可通过 `html.to.design` 插件直接采集为 Figma 图层。

---

## 2. 在 Figma 桌面端生成原生可编辑图层与 `.fig` 文件（零 MCP 额度）

1. 在 Figma 桌面客户端新建一个空白 Design 文件，先通过 `Plugins → Development → New plugin...` 为本项目签发一次本地开发插件的 `manifest.json`（只需做一次）。
2. 在本仓库根目录运行：
   ```powershell
   node docs/设计方案/figma/office-agent-v21-local/build_local_figma.cjs --export-plugin "C:/你的插件目录/manifest.json" "C:/临时目录/office-agent-figma-plugin"
   ```
3. 在 Figma 桌面端选择 `Plugins → Development → Import plugin from manifest...` 导入新目录里的 `manifest.json` 并运行：
   - 自动建立 3 个页面（若 Starter 限额不允许加页则自动回退到单页分区），生成本地 Design Token 变量集、3 组主组件变体集、**16 张**三栏/手机端高保真 Auto-Layout 画板（含 Demo 2 3-Agent 并行拓扑），并自动挂好全部跳转连线与 Present 起点。
4. 在 Figma 桌面端执行 `File → Save local copy...` 导出 `.fig` 文件存入 `docs/设计方案/` 即可完成离线归档。

---

## 3. 修改与重新校验

若需继续微调画板内容：
1. 编辑 [spec.json](spec.json) 或 [build_local_figma.cjs](build_local_figma.cjs)；
2. 运行 `node docs/设计方案/figma/office-agent-v21-local/build_local_figma.cjs --verify` 重新生成并校验 `review.html` 与 `code.js`；
3. 运行 `node scripts/design/export_deliverables_pdf_png.cjs` 重新导出 16 张 PNG 与整套 PDF。
