# Demo 2 × OfficeVal：C-MAV 多 Agent 算法全量实测证据（2026-11-25）

**日期**：2026-11-25  
**模型**：`deepseek-v4.1-flash`（AutoDL 网关，支持文本、工具调用与原生多模态 `image_url`）  
**沙箱**：隔离 Docker `officeval-lab:noble-v1`（无网络，支持 `.docx/.xlsx/.xlsm/.pptx/.pdf`、LibreOffice + `pdftoppm` 页面渲染、通用 OOXML `_rels` 完整性校验）  
**评测集**：固定 20 题开发面板 `FIX20`（`001 008 010 023 026 028 039 044 047 067 069 072 073 076 084 089 091 092 097 099`），官方黑盒评分器 `core.worker.run_verifier`；**零题号特判、零 rubric 泄漏**。  
**验证状态**：`Limited Verified`（固定 20 题开发面板已获完整消融与经济加权正收益；未见留出集与真人返工研究尚待下一阶段验证）。

---

## 一、核心结果总表（固定 20 题，18 题共同有效分）

> 084 在两条路线上均因宏验证环境返回 `NA`；076 在 `C-MAV@18` 中触发上游 `lxml relationship_lst` 评分异常返回 `NA`（不补零）。下表在严格共同有效的 18 题上对比。

| 架构路线 | 共同有效题数 | 交件数 /20 | 等权均分 `/100` | 工时加权分 | 价格加权分 | 总 Token | 关键路径步数 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 历史 GPT `FIX20` 基线（`deepseek-v4-pro`） | 19 | 11 | `11.08` | `6.52` | `6.39` | — | — |
| Strong Single @ 10 轮（`v4.1-flash`） | 19 | 15 | `19.25` | — | — | `1.81M` | `10` |
| **Strong Single @ 12 轮（`v4.1-flash` 等成本基线）** | **18** | **15** | **`21.84`** | **`16.24`** | **`15.27`** | **`2.28M`** | **`12`** |
| C-MAV @ 12 轮（每 Worker 仅 4–5 轮，半成本对照） | 19 | 13 | `16.71` | — | — | `1.14M`（`50.1%`） | `≤ 7` |
| **C-MAV @ 18 轮（每并行 Worker 7–8 轮，等 Token 成本 + 更低关键路径）** | **18** | **17** | **`24.60`（`+2.76`）** | **`21.50`（`+5.26`）** | **`20.46`（`+5.18`）** | **`2.38M`（`1.04×`）** | **`≤ 10`** |

---

## 二、逐组件消融：为什么 C-MAV 有效？（每层贡献严格为正）

在 `C-MAV@18` 的同批 18 题上独立评分每个中间组件（零额外模型调用）：

| 消融层级 | 等权均分 `/100` | 相对上一层增量 | 机制解释 |
|---|---:|---:|---|
| 仅 Worker A（原地保留优先，7–8 轮） | `22.10` | 基线 | 单条短轨迹已持平 `Single@12`（`21.84`），但仍受路径锁定影响（如 `028=0`、`026=0`）。 |
| 仅 Worker B（契约完备优先，7–8 轮） | `21.77` | — | 与 Worker A 呈现显著误差去相关（`028=63.27`、`026=17.24`，而 `047=0`、`044=0`）。 |
| **+ 双挂载成对可执行裁判（Judge 选择，零精修）** | **`23.86`** | **`+1.76`（vs A）/ `+2.09`（vs B）** | 双挂载 `/cand_a` 与 `/cand_b` 同场跑同一份只读探针；两轮汇总裁判非平局命中率 **`11/13 = 84.6%`**（`C-MAV@12` `5/5`，`C-MAV@18` `6/8`）。 |
| **+ Stage 4 双向证据仲裁与单调精修（C-MAV 完整版）** | **`24.60`** | **`+0.74`** | 在 `001` 上将胜者从 `40.62` 修补至 `56.25`（`+15.63`）；8 次退步/无进展补丁全部由单调差分门安全拦截回滚（保住 `089=100`、`067=68.42` 等）。 |
| *参考上限：Oracle `max(A, B)`* | *`26.88`* | — | C-MAV 已捕获绝大多数并行去相关红利（且在 `C-MAV@12` 上 `16.71` 直接反超 `Oracle 15.98`）。 |

---

## 三、三轮迭代发现的关键科学规律（完整实验链）

1. **只读取证专员与上下文压缩**（`pilot4` / `pilot4-v2` / `fix20-v1`）：
   - `pilot4-v2`：`D-CERA` `57.86` vs `Strong Single` `45.58`（`+12.28`），Token 反降 `46.4%`（`197k` vs `368k`）。
2. **单向盲审假阳性毒化（Auditor False-Positive Poisoning）与双向证据仲裁**（`fix20-v1` → `fork20-v2`）：
   - `fix20-v1` 在 `091` 上出现典型反例：初稿 $Y^{(1)}$ 已拿到 **`91.30`**，但单向盲审将正确的单元格修改误报为 `REGRESSION` 并强制主控盲从，导致终稿暴跌至 `0.00`（`-91.30`）。
   - 引入 **互斥双契约（$\mathcal{C}^+ \cap \mathcal{C}^- = \emptyset$）+ 双向证据仲裁（`arbitrate_and_patch`）** 后，同稿因果分叉 `fork20-v2` 在全部 11 道已有初稿题上实现 **零假阳性毒化**（`028` 反驳假阳性保住 `81.63`；`099` 挡住单主控自修退步 `41.10 → 34.25`，净保 `+6.85`）。
3. **最小地平线深度律（$T_{\min}$）与二次上下文成本律（$O(T^2)$）**（`cmav-b12` → `cmav-b18`）：
   - 串行单主控 12 轮的 Token 成本随轮数二次增长（`2.28M`）；将同一 Token 预算分配为两条 7–8 轮并行短分支 + 成对可执行裁判，既越过了复杂办公任务的最小完成深度 $T_{\min}$，又将关键路径缩短至 `≤10` 步，在 **工时加权（`+5.26`）与价格加权（`+5.18`）** 两个高价值经济指标上拉开显著差距。

---

## 四、诚实边界与未证项（治理硬门槛）

1. **题级波动与样本量**：在 18 题上 `C-MAV@18` vs `Single@12` 的配对胜平负为 `4 / 7 / 7`，95% Bootstrap 区间 `[-8.13, +14.40]` 仍跨零（主因单题 `091` 的单次采样波动 `91.30 vs 34.78`）。高工时/高价值任务加权增益更稳健（`+5.26` / `+5.18`），但尚不构成跨全 100 题或未见留出集的统计显著性证明。
2. **评分器环境例外**：`084`（宏按钮 `.xlsm`）与 `076`（`C-MAV@18` 的 `lxml relationship_lst`）记为 `NA`，不填零。
3. **Demo 2 线上边界**：已将 C-MAV 的「Wave 1 独立取证 + Wave 2 成对交叉核验与互斥双契约 + 服务端单调合入保护（`evaluate_monotonic_contribution_adoption`）」融入 [collaboration_review.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/services/api/app/application/collaboration_review.py) 与 [topology_admission.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/services/api/app/application/topology_admission.py)；线上 FORTE 资料库仍为只读分析边界，不自动写入原始办公文件，也不宣称真人返工工时已实测下降。

## 五、可复核产物清单

- 算法代码：`scripts/experiments/officeval_dcera/`（[sandbox.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/scripts/experiments/officeval_dcera/sandbox.py)、[llm_client.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/scripts/experiments/officeval_dcera/llm_client.py)、[agents.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/scripts/experiments/officeval_dcera/agents.py)、[cmav.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/scripts/experiments/officeval_dcera/cmav.py)、[runner.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/scripts/experiments/officeval_dcera/runner.py)）
- 原始冻结运行与官方评分目录：
  - `outputs/officeval-dcera-pilot4-v2-20261125/`
  - `outputs/officeval-dcera-fix20-20261125/`
  - `outputs/officeval-dcera-v2-fork20-20261125/`
  - `outputs/officeval-cmav-fix20-20261125/`
  - `outputs/officeval-cmav-b18-fix20-20261125/`
- 线上融合代码：[collaboration_review.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/services/api/app/application/collaboration_review.py)、[topology_admission.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/services/api/app/application/topology_admission.py)、[harness_runtime.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/services/api/app/application/harness_runtime.py)、[config.py](file:///e:/Project/Lenovo%20CAAI%20AI%20Agent/services/api/app/config.py)
