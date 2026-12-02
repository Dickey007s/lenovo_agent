# C5 Figma 全场景高保真交互原型交付证据（含 C-MAV v2.1）

- **交付日期**：2026-11-30
- **Figma 文件 Key**：`6MqWYuOMFMAuOBmaHMyIDm`
- **Figma 设计文件链接**：https://www.figma.com/design/6MqWYuOMFMAuOBmaHMyIDm
- **团队与账号**：`hao wang's team`（`team::1709058094915716064`）
- **保留与未改文件**：队友 11 月 15 日交付的 `docs/设计方案/个人办公及移动办公场景交互设计方案_v2.0.docx`、11 月 21 日导出的 `个人办公及移动办公场景交互设计方案_v2.0.pdf` 及 11 月 22 日评审包 `三场景阶段评审包_20261122_v3.zip` 均保持原样未改动。

---

## 1. 页面与画板映射（对照合同 C4 / C5 与图 4–7、10–11、14–17 + C-MAV v2.1）

| 页面 | Page ID | 画板 / 模块名称 | Node ID | 尺寸 | 对应方案图号 / 增量说明 |
|---|---|---|---|---|---|
| Page 1 | `0:1` | `00 Design System & Master Components` | `1:40` | `1647×314` | 本地主组件库（5 组组件）与 Design Tokens（21 个变量、6 个文本样式） |
| Page 1 | `0:1` | `图 4 · 统一入口：三栏工作台与新建任务` | `2:2` | `1440×920` | 方案图 4（左导览 + 中任务栏 + 主工作区 + 7 预设示例预览） |
| Page 1 | `0:1` | `图 5 · Demo 1 任务详情与停点：流程走到哪、此刻谁处理` | `2:96` | `1440×920` | 方案图 5（工作流树 L1/L3/L2 + 「现在要你做的事 / 系统已处理」双分区） |
| Page 1 | `0:1` | `图 6 · Demo 1 问题审查页：先看双侧原文证据，再看影响` | `2:196` | `1440×920` | 方案图 6（问题处置单 + 双侧 `EvidenceExcerptCard` 逐字定位高亮） |
| Page 1 | `0:1` | `图 7 · Demo 1 决断区：先形成判断，再对照建议（防锚定）` | `2:285` | `1440×920` | 方案图 7（三项业务口径单选 + 默认折叠「对照 Agent 建议」防锚定） |
| Page 2 | `1:2` | `图 10 · Demo 2 纪要拆待办：先给人核对原句，确认前零启动` | `2:377` | `1440×940` | 方案图 10（2 项候选待办附原句 + 1 项人工跟进隔离 + 确认前零启动） |
| Page 2 | `1:2` | `图 11（展开态）· Demo 2 多待办工作流树与两种停点` | `2:439` | `1440×960` | 方案图 11 展开态（`1/2` 进度：权限项只读阻断 vs 岗位项单主控快路径） |
| Page 2 | `1:2` | `图 11（收起态 · 折叠验收修复版）· 收起流程不改变任务进度` | `2:533` | `1440×860` | **修复旧版云端缺陷**：收起 6 个流程节点后仍保持同一批 `1/2` 进度与顺序 |
| Page 2 | `1:2` | `图 11 详情 · 停点边界与岗位原文逐行核对` | `2:588` | `1440×900` | 只读阻断回执（无批准权限按钮）+ JD 第 10–11 行原文与单主控准入说明 |
| Page 2 | `1:2` | `增补图 12A · Demo 2 核心算法闭环：零超参不变量门（v(Y_A)=0 单路快路径）` | `2:653` | `1440×960` | **11 月 28 日闭环增量**：`invariant-gate.v1` 五项 OOXML 检查通过 → `single_fast_path` |
| Page 2 | `1:2` | `增补图 12B · Demo 2 核心算法闭环：C-MAV v2.1 异构双工与视觉差分裁判（v(Y_A)≥1 升级）` | `2:715` | `1440×960` | **11 月 28 日闭环增量**：`v(Y_A)≥1` 触发 `Worker B` + OOXML Diff 引导视觉裁判 + Full-100 指标 |
| Page 3 | `1:3` | `图 14 · Demo 3 事项入口：L1–L5 五档案例与 12 个边界预设` | `2:801` | `1440×920` | 方案图 14（L1–L5 典型办公动作与固定规则判定入口） |
| Page 3 | `1:3` | `图 15 · Demo 3 Risk Lens：五因子判定过程与 L4 三项就地强确认` | `2:872` | `1440×980` | 方案图 15（五因子下限表高亮驱动行 + AL 公式 + DR-0113 三项就地勾选） |
| Page 3 | `1:3` | `图 16 · Demo 3 澄清后重判（案例 C06：“交给王工”从 L4 降到 L3）` | `2:954` | `1440×920` | 方案图 16（不明按高 L4 → 一次只问一件事 → 选研发组王工后第 2 版重判 L3） |
| Page 3 | `1:3` | `图 17 · Demo 3 移动端共驾三连屏（390×844 × 3 视口 + R13 规范）` | `2:1012` | `1298×960` | 方案图 17（3 张真 `390×844` 手机端屏：完整内容、五因子表、强确认与离开不等于同意） |
| Page 3 | `1:3` | `附 · 人机共驾 L0–L5 六级联动速查图` | `2:1071` | `1440×620` | L0–L5 下限因子、AL 上限与界面行为对照表 |

---

## 2. Design System Tokens 与组件化结构

- **Local Variable Collection**：`Office Agent Design Tokens`（Mode：`Default`）
  - 15 个语义色变量（已按用途配置 `FRAME_FILL` / `SHAPE_FILL` / `TEXT_FILL` / `STROKE_COLOR` scopes 及 `WEB` CSS 变量映射）：`color/bg/canvas`、`color/bg/paper`、`color/bg/rail`、`color/text/ink`、`color/text/secondary`、`color/text/muted`、`color/border/subtle`、`color/brand/blue`、`color/brand/blue-soft`、`color/semantic/green`、`color/semantic/green-soft`、`color/semantic/amber`、`color/semantic/amber-soft`、`color/semantic/red`、`color/semantic/red-soft`。
  - 6 个圆角与间距变量：`radius/sm` (6)、`radius/md` (10)、`radius/lg` (14)、`space/sm` (8)、`space/md` (16)、`space/lg` (24)。
- **Master Components & Variant Sets（`00 Design System & Master Components`, `1:40`）**：
  - `StatusBadge`（`1:53`，5 个 `tone` 变体，绑定文本属性 `Label#1:0`）
  - `ActionButton`（`1:62`，4 个 `variant` 变体，绑定文本属性 `Label#1:6`）
  - `RailNavItem`（`1:73`，2 个 `state` 变体，含 SVG 图标与 `Label#1:11`）
  - `WorkflowStageCard`（`1:99`，4 个 `state` 变体，绑定 `Title#1:14`、`Risk#1:19`、`Status#1:24`）
  - `EvidenceExcerptCard`（`1:100`，绑定 `Source#1:29`、`Locator#1:30`、`Excerpt#1:31`）

---

## 3. 程序化结构回读与视觉校验结果

通过 `use_figma` 在三个页面分别执行全子树只读回读与渲染截图核查（并针对首次截图发现的 `图 4` 右边距偏紧、`增补图 12B` 四列超出 `2px`、`图 15` 表格列对齐、`图 17` 容器贴合与移动端全宽按钮以及 `六级速查图` 留白问题完成一次定点视觉修复并再次截图复验）：

| 校验页面 | 节点统计（15 个业务画板内） | Prototype 起点 (`flowStartingPoints`) | 有效点击连线 | `IMAGE` 截图贴图数 | 字体校验 (`Noto Sans SC`) | 文本塌缩 / 越界溢出 |
|---|---|---|---|---:|---|---|
| Page 1 (`0:1`) | `FRAME: 107`, `VECTOR: 36`, `TEXT: 157`, `INSTANCE: 59` | 1 (`2:2` Demo 1) | 12 / 12 有效 | 0 | 100% 通过 (`0` 异常) | `0` 塌缩 / `0` 溢出 |
| Page 2 (`1:2`) | `FRAME: 128`, `VECTOR: 52`, `TEXT: 163`, `INSTANCE: 60` | 2 (`2:377` Demo 2, `2:653` C-MAV v2.1) | 15 / 15 有效 | 0 | 100% 通过 (`0` 异常) | `0` 塌缩 / `0` 溢出 |
| Page 3 (`1:3`) | `FRAME: 85`, `VECTOR: 24`, `TEXT: 149`, `INSTANCE: 54` | 1 (`2:801` Demo 3) | 11 / 11 有效 | 0 | 100% 通过 (`0` 异常) | `0` 塌缩 / `0` 溢出 |

---

## 4. 方案 B 本地高保真生成包与 Demo 2 截图刷新工具（2026-11-30 增补）

由于 Figma Starter 账号在同步第 3 页文案更新时触发月度 MCP 限额（Page 1 与 Page 2 已完成 `"办公 Agent"` 与 `[真实文档实战 | 会议待办]` 文案同步，Page 3 保留初版原生图层与完整跳转），本轮同时交付完全不依赖云端配额的**方案 B 本地高保真包**与**截图刷新脚本**：

- **本地高保真源包**：`docs/设计方案/figma/office-agent-v21-local/`
  - [spec.json](../设计方案/figma/office-agent-v21-local/spec.json)：三场景 15 屏全量规格，Demo 2 最新界面单独以 `"demo2_cmav_preview": true` 隔离（含 `0/5 违背 · 单 Agent 放行` / `违背 2/5 项 · 升级多 Agent` 预置文案），便于另一对话完成最终前端样式后单文件更新。
  - [build_local_figma.cjs](../设计方案/figma/office-agent-v21-local/build_local_figma.cjs)：零外部依赖构建脚本，生成三栏高保真离线交互页 [review.html](../设计方案/figma/office-agent-v21-local/review.html) 与 Figma 桌面端原生开发插件 [code.js](../设计方案/figma/office-agent-v21-local/code.js)，支持 `--export-plugin` 与 `--verify` VM 模拟验证（3 页、15 屏、幂等重跑拦截均通过）。
- **Demo 2 截图刷新脚本**：`scripts/refresh_demo2_design_screenshots.cjs`
  - 默认仅输出至 `outputs/demo2-screenshots-refresh/`（不改动既有截图）；待前端新样式定稿并加 `--apply` 运行时，自动把 `2026-11-15` 原始 `d2*` / `b4*` / `b5*` 备份到 `docs/设计方案/screenshots/archive-20261115/` 后再覆盖更新。

---

## 5. 核验边界（Epistemic Boundary）

- **已验证**：
  1. **方案 A 云端 Figma**：3 页 15 张高保真桌面/移动界面与 38 条 Prototype 连线已生成并通过 `use_figma` 回读及渲染截图核验（`0` 整页贴图、`100%` `Noto Sans SC` 字体、`0` 文本塌缩/溢出）；Page 1/2 已完成真实 UI 术语同步，Page 3 在 Starter 限额前保留初版可用图层。
  2. **方案 B 本地生成包**：`node docs/设计方案/figma/office-agent-v21-local/build_local_figma.cjs --verify` 在 Node `vm` 模拟 Figma Plugin API 下验证通过（3 页、15 个画板、幂等防覆盖）；`code.js` 与 `refresh_demo2_design_screenshots.cjs` 均通过语法与 `--help` 检查。
- **未代签事项**：本交付未修改 `apps/web/` 与 `services/api/`（避让另一并发对话的界面样式修改）；未覆盖原 `docs/设计方案/screenshots/` 截图（待最终样式定稿后由用户执行 `--apply`）；真实用户理解测试、Figma 桌面端实机 `.fig` 导出及合同“个人出行”范围变更书面签认仍各自单列。

---

## 6. 2026-12-02 v4.0 旗舰视觉升级与导出复核

- **视觉概念探索**：调用内置高清图像生成子代理（非外部 `gpt-image2.5`）生成 4 张旗舰级 UI 视觉参考稿（Demo 1 三栏工作台、Demo 2 `C-MAV v2.1` 3-Agent 并行拓扑、Demo 3 Risk Lens 安全驾驶舱、Demo 3 iPhone 16 Pro 移动端三连屏），仅作视觉设计语言参考，未向 Figma 贴入任何整页截图。
- **本地零额度旗舰包升级（`docs/设计方案/figma/office-agent-v21-local/`）**：
  - 全部 16 屏升级至 v4.0 旗舰视觉体系（瓷白画布 `#F4F6FB`、多层柔和投影、蓝紫渐变 CTA、SVG 图标、3-Agent 异质并行渐变卡 + SVG 双分支贝塞尔合流曲线 + 迷你幻灯片差分缩略图、Risk Lens `L0–L5` 风险光谱条与 5 点严重度指示器、iPhone 16 Pro 灵动岛移动端三连屏）。
  - `node docs/设计方案/figma/office-agent-v21-local/build_local_figma.cjs --verify` 验证通过（3 页、16 屏、幂等防覆盖），`code.js` 语法检查通过。
  - 重新导出 16 张高清 PNG（`exports/png/01_fig4_entry.png` – `16_fig_guide.png`）与 16 页高清 PDF（`exports/办公Agent_Figma高保真交互原型_v3.0.pdf`），已完成 6 张核心屏目视复核并修复两处微瑕（`10_fig12a_fastpath.png` 双勾选符号与左侧栏底部沙箱标签单字换行）。
- **云端 Figma MCP 状态（透明记录）**：对云端文件 `6MqWYuOMFMAuOBmaHMyIDm` 发起 `create_session`（`f05904ec-c746-491c-8f73-df01c0b9c132`）后执行并行 `use_figma` 重建时，Figma Starter 账号触发套餐 MCP 调用次数上限（`You've reached the Figma MCP tool call limit on the Starter plan`）；已按零额度方案 B 完整交付 `code.js`（可在 Figma 桌面端零额度一键生成全部 16 屏原生可编辑矢量图层并保存 `.fig`）、交互预览 `review.html` 及全套高清 PDF/PNG。
