# 办公 Agent 本地高保真 Figma 原型包（方案 B · 零额度生成）

本目录是针对 11 月 21 日旧版极简文字卡片的**高保真三栏工作台升级版**，覆盖三场景 **15 张高保真界面**（图 4–7、图 10–11 及折叠修复、增补图 12A/12B `C-MAV v2.1` + 零参数不变量门、图 14–17 及 390px 移动端三连屏、L0–L5 速查表），**完全不消耗云端 Figma MCP 额度**。

---

## 1. 本地直接交互预览（无需 Figma 账号）

直接用浏览器打开 [review.html](review.html)：
- 左侧导览栏与真实前端一致（`办公 Agent` · `Demo 1 · 单任务协作` / `Demo 2 · 自适应执行` / `Demo 3 · 人机共驾` + `共享资料库 97 份只读原件`）。
- Demo 2 顶部自带 `[真实文档实战 | 会议待办]` 双标签切换；支持 1440px 桌面端与 390px 移动端视口预览，也可通过 `html.to.design` 插件直接采集为 Figma 图层。

---

## 2. 在 Figma 桌面端生成原生可编辑图层与 `.fig` 文件（零 MCP 额度）

1. 在 Figma 桌面客户端新建一个空白 Design 文件，先通过 `Plugins → Development → New plugin...` 为本项目签发一次本地开发插件的 `manifest.json`（只需做一次）。
2. 在本仓库根目录运行：
   ```powershell
   node docs/设计方案/figma/office-agent-v21-local/build_local_figma.cjs --export-plugin "C:/你的插件目录/manifest.json" "C:/临时目录/office-agent-figma-plugin"
   ```
3. 在 Figma 桌面端选择 `Plugins → Development → Import plugin from manifest...` 导入新目录里的 `manifest.json` 并运行：
   - 自动建立 3 个页面（若 Starter 限额不允许加页则自动回退到单页分区），生成本地 Design Token 变量集、3 组主组件变体集、15 张三栏/手机端高保真 Auto-Layout 画板，并自动挂好全部跳转连线与 Present 起点。
4. 在 Figma 桌面端执行 `File → Save local copy...` 导出 `.fig` 文件存入 `docs/设计方案/` 即可完成离线归档。

---

## 3. 等另一对话敲定 Demo 2 最终样式后的同步步骤

当前 `spec.json` 中标有 `"demo2_cmav_preview": true` 的 `增补图 12A` / `增补图 12B` 为样式预置稿。等另一对话完成前端最终样式后：
1. 运行 `scripts/refresh_demo2_design_screenshots.cjs` 刷新 `docs/设计方案/screenshots/` 和 `prototype/boards/` 的 Demo 2 截图；
2. 按定稿文案微调 [spec.json](spec.json) 中的 `fig12a_fastpath` / `fig12b_escalate` 块；
3. 重新执行 `node build_local_figma.cjs --verify` 生成新版 `review.html` 与 `code.js`，并在 Figma 桌面端重新运行一次即可。
