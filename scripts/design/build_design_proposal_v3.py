"""Build docs/设计方案/个人办公及移动办公场景交互设计方案_v3.0.docx from v2.0.docx.

Preserves frozen v2.0.docx and all original Chapter 2 (Demo 1) / Chapter 4 (Demo 3)
content and styling, while upgrading:
- Cover & Metadata (v3.0, 2026 年 12 月)
- Chapter 1: Scope alignment note (three office scenarios), locked model DeepSeek-V4.1-Flash,
  updated system architecture (图 2 + T05) with invariant-gate.v1 & C-MAV v2.1
- Chapter 3 (Demo 2): Full upgrade to C-MAV v2.1 + Zero-Hyperparameter Invariant Escalation
  Gate (invariant-gate.v1), updated flow (图 9), live UI screenshots (图 10 / 图 11 / 图 11b),
  technical path (图 12), 5 core innovations (T14), and OmegaUse-OfficeVal Full-100 empirical
  benchmark table + charts
- Chapter 5 & Appendices A/B: Updated test coverage, Full-100 summary, Figma v2.1 package,
  and new 3-video high-fidelity suite
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Inches, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[2]
DOC_DIR = ROOT / "docs/设计方案"
V2_DOCX = DOC_DIR / "个人办公及移动办公场景交互设计方案_v2.0.docx"
V3_DOCX = DOC_DIR / "个人办公及移动办公场景交互设计方案_v3.0.docx"
V3_FIG = DOC_DIR / "figures/v3"


def replace_paragraph_text(p: Paragraph, new_text: str) -> None:
    """Replace text while preserving the first run's font formatting if present."""
    if p.runs:
        p.runs[0].text = new_text
        for r in p.runs[1:]:
            r.text = ""
    else:
        p.text = new_text


def replace_paragraph_image(p: Paragraph, img_path: Path, width_in: float = 5.77) -> None:
    p.clear()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))


def insert_paragraph_after(
    anchor: Paragraph,
    text: str = "",
    *,
    style: str | None = None,
    align: WD_ALIGN_PARAGRAPH | None = None,
    bold: bool = False,
    font_size_pt: float | None = None,
    color_rgb: tuple[int, int, int] | None = None,
) -> Paragraph:
    new_p_el = OxmlElement("w:p")
    anchor._p.addnext(new_p_el)
    new_p = Paragraph(new_p_el, anchor._parent)
    if style:
        new_p.style = style
    if align is not None:
        new_p.alignment = align
    if text:
        r = new_p.add_run(text)
        if bold:
            r.bold = True
        if font_size_pt is not None:
            r.font.size = Pt(font_size_pt)
        if color_rgb is not None:
            r.font.color.rgb = RGBColor(*color_rgb)
    return new_p


def insert_picture_with_caption_after(
    anchor: Paragraph,
    img_path: Path,
    caption: str,
    width_in: float = 5.77,
    caption_ref: Paragraph | None = None,
) -> Paragraph:
    p_img = insert_paragraph_after(anchor, align=WD_ALIGN_PARAGRAPH.CENTER)
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))
    p_cap = insert_paragraph_after(
        p_img,
        caption,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        font_size_pt=9.5,
        color_rgb=(98, 115, 138),
    )
    if caption_ref is not None and caption_ref.style is not None:
        p_cap.style = caption_ref.style
    return p_cap


def set_cell_text(cell, text: str) -> None:
    if cell.paragraphs:
        p = cell.paragraphs[0]
        replace_paragraph_text(p, text)
        for extra in cell.paragraphs[1:]:
            replace_paragraph_text(extra, "")
    else:
        cell.text = text


def append_row_cloned(table: Table, values: list[str]) -> None:
    """Append a row by cloning the last row's XML to preserve borders/padding/fonts."""
    new_tr = deepcopy(table.rows[-1]._tr)
    table._tbl.append(new_tr)
    row = table.rows[-1]
    for idx, val in enumerate(values):
        if idx < len(row.cells):
            set_cell_text(row.cells[idx], val)


def replace_table_rows(table: Table, data_rows: list[list[str]]) -> None:
    """Keep header row (row 0), replace all body rows preserving row-1 styling."""
    template_tr = deepcopy(table.rows[1]._tr)
    while len(table.rows) > 1:
        table._tbl.remove(table.rows[-1]._tr)
    for vals in data_rows:
        new_tr = deepcopy(template_tr)
        table._tbl.append(new_tr)
        row = table.rows[-1]
        for idx, val in enumerate(vals):
            if idx < len(row.cells):
                set_cell_text(row.cells[idx], val)


def insert_table_after(
    anchor: Paragraph,
    ref_table: Table,
    headers: list[str],
    data_rows: list[list[str]],
) -> Table:
    """Clone a reference table's XML styling and insert cleanly after `anchor`."""
    new_tbl_el = deepcopy(ref_table._tbl)
    anchor._p.addnext(new_tbl_el)
    tbl = Table(new_tbl_el, anchor._parent)

    # Adjust column count if needed by removing extra cols or keeping matching count
    cur_cols = len(tbl.columns)
    target_cols = len(headers)
    if cur_cols != target_cols:
        # Rebuild clean grid with matching col count while keeping tblPr styling
        tbl_pr = deepcopy(tbl._tbl.tblPr)
        parent = tbl._tbl.getparent()
        idx = parent.index(tbl._tbl)
        parent.remove(tbl._tbl)
        fresh = anchor._parent.add_table(rows=1 + len(data_rows), cols=target_cols, width=Inches(6.2))
        fresh._tbl.remove(fresh._tbl.tblPr)
        fresh._tbl.insert(0, tbl_pr)
        parent.insert(idx, fresh._tbl)
        tbl = fresh
        for c_idx, h in enumerate(headers):
            set_cell_text(tbl.rows[0].cells[c_idx], h)
            for r in tbl.rows[0].cells[c_idx].paragraphs[0].runs:
                r.bold = True
        for r_idx, row_vals in enumerate(data_rows, start=1):
            for c_idx, val in enumerate(row_vals):
                set_cell_text(tbl.rows[r_idx].cells[c_idx], val)
        return tbl

    for c_idx, h in enumerate(headers):
        set_cell_text(tbl.rows[0].cells[c_idx], h)
    replace_table_rows(tbl, data_rows)
    return tbl


def main() -> None:
    required_imgs = [
        V3_FIG / "f02_arch_v3.png",
        V3_FIG / "f05_demo2_flow_v3.png",
        V3_FIG / "f06_demo2_tech_v3.png",
        V3_FIG / "d2_v3_minutes_gate.png",
        V3_FIG / "d2_v3_cmav_fastpath.png",
        V3_FIG / "d2_v3_cmav_escalate.png",
        V3_FIG / "chart_full100_leaderboard.png",
        V3_FIG / "chart_gate_split_and_f04.png",
    ]
    missing = [str(p) for p in required_imgs if not p.exists()]
    if missing:
        raise FileNotFoundError(f"Missing required v3 figures: {missing}")

    doc = docx.Document(str(V2_DOCX))
    ps = doc.paragraphs
    ts = doc.tables

    # ------------------------------------------------------------------
    # 1. Cover & Metadata (T00)
    # ------------------------------------------------------------------
    replace_paragraph_text(ps[2], "AI Agent 交互研究 · 三个场景的完整交互设计方案（v3.0 含 Demo 2 C-MAV v2.1 核心算法）")
    set_cell_text(ts[0].rows[3].cells[1], "v3.0（在 v2.0 基础上升级 Demo 2 核心算法与实证）")
    set_cell_text(ts[0].rows[4].cells[1], "2026 年 12 月")

    # ------------------------------------------------------------------
    # 2. Chapter 1: Scope, Model Lock, Architecture
    # ------------------------------------------------------------------
    replace_paragraph_text(
        ps[42],
        "本方案对应《AI Agent 交互研究》课题协议（编号 2025CAAI-LENOVO-02）验收指标第 3 条“设计方案”，"
        "给出三个办公场景的完整交互设计。每个场景包含六部分：场景需求说明书、用户流程图、交互原型图、技术实现路径、"
        "创新点与亮点、用户体验指标。三个场景均已在原型系统中端到端实现；v3.0 版本在保留 v2.0 场景一与场景三全部基线的基础上，"
        "重点同步了 2026 年 11 月底至 12 月初定稿的 Demo 2 核心算法（C-MAV v2.1 异构协同验证框架与零超参数不变量升级门控 "
        "invariant-gate.v1）、OmegaUse-OfficeVal Full-100 全量评测结果及最新实机界面与演示视频。",
    )
    replace_paragraph_text(
        ps[43],
        "范围说明：本方案取代此前提交的《个人办公及移动办公场景需求分析》中的旧版场景划分，经阶段评审确认聚焦为个人固定办公（单任务协作）、"
        "个人协同办公（自适应执行）与个人移动办公（人机共驾，含手机端）三个高频办公场景（替代原协议中低频的“个人出行”场景），"
        "确保三个场景共享同一工作台、同一规则基线与同一风险治理框架。",
    )
    replace_paragraph_text(
        ps[44],
        "配套交付物：原型系统代码仓库；Figma 高保真可编辑原型（云端链接 6MqWYuOMFMAuOBmaHMyIDm 与本地零额度生成包 "
        "docs/设计方案/figma/office-agent-v21-local/）；三场景高保真演示视频（docs/设计方案/演示视频/）；"
        "《人机共驾设计指导手册》v1.1 与《边界情形与接管案例库》v1.2。",
    )

    # T01: Index table
    set_cell_text(ts[1].rows[3].cells[2], "3.3 · 图 10–11c")
    set_cell_text(ts[1].rows[4].cells[2], "3.4 · 图 12")

    # T02: Three scenarios comparison (Demo 2 column = col 2)
    set_cell_text(ts[2].rows[2].cells[2], "何时单 Agent 直达，何时触发异构多 Agent 核验")
    set_cell_text(ts[2].rows[3].cells[2], "主 Agent（保真优先）+ 零参数不变量门控触发的 C-MAV v2.1 异构协同")
    set_cell_text(ts[2].rows[4].cells[2], "确认待办、不变量告警审阅、人工门")
    set_cell_text(ts[2].rows[5].cells[2], "默认单路快路径，客观违背才升级")
    set_cell_text(ts[2].rows[6].cells[2], "会议纪要拆待办；OmegaUse-OfficeVal 真实复杂文档实战（PPT/Excel/Word）")

    # 图 2 Architecture & T05
    replace_paragraph_image(ps[58], V3_FIG / "f02_arch_v3.png", 5.77)
    replace_paragraph_text(ps[59], "图 2 技术架构：模型提议，服务端决定（v3.0 集成零参数不变量门控与 C-MAV v2.1）")
    set_cell_text(
        ts[5].rows[1].cells[1],
        "规划模型拆工作项；服务端校验计划；前置 7 规则拓扑准入 + 执行后零参数不变量升级门控（单路放行 / C-MAV 多 Agent 升级）",
    )
    set_cell_text(
        ts[5].rows[1].cells[2],
        "harness_runtime.py、topology_admission.py、post_risk_gate.py",
    )
    set_cell_text(
        ts[5].rows[3].cells[1],
        "单任务协作、多待办与复杂文档 C-MAV v2.1 自适应执行、办公动作人机共驾",
    )
    set_cell_text(
        ts[5].rows[3].cells[2],
        "harness_runtime.py、officeval_live_runtime.py、office_action_policy.py",
    )
    set_cell_text(
        ts[5].rows[4].cells[1],
        "证据门、零参数 OOXML/运行态不变量体检、单调采用门、人工门、受限拦截、改版重核",
    )
    set_cell_text(
        ts[5].rows[4].cells[2],
        "post_risk_gate.py、collaboration_review.py、risk_judgement.py",
    )

    # P064: Fix model lock (NO "DeepSeek V4 Pro"!)
    replace_paragraph_text(
        ps[64],
        "两种运行模式：真实模式严格锁定调用 DeepSeek-V4.1-Flash（deepseek-v4.1-flash，开启 thinking=enabled，"
        "OpenAI 兼容接口，实验与运行态全程锁模无降级）；复杂 Office 文档实战在隔离容器沙箱 officeval-lab:noble-v2 "
        "中执行真实文件编辑与渲染；演示模式由离线规则模拟规划与分析，不调用模型，适合网络不稳定时演示。",
    )

    # ------------------------------------------------------------------
    # 3. Chapter 3: Demo 2 Core Algorithm & Innovation Overhaul
    # ------------------------------------------------------------------
    replace_paragraph_text(
        ps[114],
        "本场景面向多事项协同与复杂办公文档交付：一方面支持从会议纪要拆出多条待办并按规则协同推进；"
        "另一方面针对真实 Word/Excel/PPT 复杂文档编辑中“盲目全量多 Agent 反而产生负收益”的行业痛点，"
        "提出并落地了核心算法——零超参数不变量升级门控（invariant-gate.v1）与异构协同验证框架（C-MAV v2.1）："
        "默认由保真优先的单 Agent（Worker A）走快路径交付，仅当服务端零 LLM 不变量体检检测到结构损坏、"
        "证据冲突或未收敛时，才按 Fail-Closed 原则自动升级为完备优先 Worker B + Zero-LLM OOXML 语义 Diff "
        "+ 差异引导视觉成对评审（Diff-Guided Visual Pairwise Judge）。",
    )
    set_cell_text(ts[11].rows[1].cells[1], "默认单路快路径，客观违背才升级（只在关键处找人与加算力）")
    set_cell_text(ts[11].rows[3].cells[1], "会议纪要多部门待办整理；跨文件复杂文档编辑（Excel→PPT 图表表格联动、PPT 排版动画、Word/PDF 汇总保真）")
    set_cell_text(ts[11].rows[4].cells[1], "多 Agent 盲目并行不仅成本翻倍，同质采样与盲评漂移还会导致复杂文档得分低于强单 Agent（-1.68 至 -9.90 分）")
    set_cell_text(ts[11].rows[5].cells[1], "不为并行而并行；不依赖黑盒路由或脆弱的小数权重调参；不破坏原文档公式/VBA/图表结构")

    replace_paragraph_text(
        ps[117],
        "双典型任务链：① 会议待办路径：用户粘贴会议纪要，系统拆出 3 项待办并逐条附纪要原句，用户核对后点“开始全部待办”，"
        "每条待办在执行后经过服务端零参数不变量体检（I01–I04），界面直接显示“零违背 · 单 Agent 快路径放行”或触发升级核验。"
        "② 真实文档实战路径（OmegaUse-OfficeVal）：用户选择真实 Office 复杂任务（如 PPT 第 4 页图文重排、Excel 多子表公式汇总、"
        "PDF 收支表整理至 Word），系统先提取零 LLM 的 OOXML 结构指纹并由 Worker A（保真优先）首轮执行；"
        "若物理不变量 F01–F03 零违背（v=0，占 Full-100 的 69%），直接快路径放行；若命中任一违背（v≥1，占 31%），"
        "自动拉起 Worker B（完备优先）+ Zero-LLM 深度 OOXML 语义 Diff + Diff-Guided 视觉成对评审，择优后经单调采用门交付。",
    )

    # T12: Add F2-10, F2-11, F2-12
    append_row_cloned(
        ts[12],
        [
            "F2-10",
            "零参数不变量升级门控",
            "P0",
            "invariant-gate.v1：零 LLM 调用、零调参权重，基于运行态事实（I01–I04）与 OOXML 物理指纹（F01–F03）判定 v=0 快路径放行或 v≥1 触发多 Agent 升级",
        ],
    )
    append_row_cloned(
        ts[12],
        [
            "F2-11",
            "C-MAV v2.1 异构协同引擎",
            "P0",
            "保真优先 Worker A + 完备优先 Worker B + Zero-LLM 深度 OOXML 语义 Diff + Diff-Guided 视觉成对评审，受单调合入门控保护",
        ],
    )
    append_row_cloned(
        ts[12],
        [
            "F2-12",
            "C-MAV 拓扑与实证对比面板",
            "P1",
            "前端 cmav-visualizer.tsx 实时渲染 7 节点执行拓扑、不变量体检清单、A/B 语义 Diff 高亮与文档渲染前后对比",
        ],
    )

    replace_paragraph_text(ps[120], "单 Agent 默认优先，不变量违背才升级：69% 的稳妥任务由单路快路径直接放行，避免额外算力与评审漂移。")
    replace_paragraph_text(ps[121], "门控完全透明可核查：不变量体检结果（几项通过、哪项违背、为何放行或升级）直接以自然语言徽章展示，拒绝黑盒路由。")
    replace_paragraph_text(ps[122], "用户只在关键处介入：开始前确认待办/任务指纹，执行中仅在人工门或复核提示处打扰；单调采用门保证升级绝不覆盖退化。")

    # 图 9 & T13
    replace_paragraph_image(ps[124], V3_FIG / "f05_demo2_flow_v3.png", 5.77)
    replace_paragraph_text(ps[125], "图 9 Demo 2 用户流程：纪要协同与不变量触发的 C-MAV 自适应执行")
    replace_table_rows(
        ts[13],
        [
            ["1 双入口输入", "粘贴会议纪要或选择真实文档任务", "—", "—", "解析文档 OOXML 结构指纹"],
            ["2 拆解与核对", "核对待办原句或任务指纹，点启动", "拆出待办并附纪要原句", "—", "校验只读边界与任务合法性"],
            ["3 前置准入", "—", "制定计划并说明委派收益", "—", "7 条确定性规则拦截伪并行"],
            ["4 首轮执行", "—", "Worker A（保真优先）首轮执行", "—", "隔离沙箱执行与轨迹落盘"],
            ["5 零参数不变量门", "—", "—", "—", "核查 I01–I04 / F01–F03：v=0 放行，v≥1 升级"],
            ["6 异构协同核验", "遇人工门时处理", "v=0 时直接进入交付", "v≥1 启动 Worker B + 语义 Diff + 视觉评审", "单调采用门防覆盖退化"],
            ["7 透明交付", "查看不变量徽章、前后渲染对比", "汇总交付并逐项注明出处", "—", "保存版本化回执与拓扑日志"],
        ],
    )

    # 3.3 交互原型图 (图 10, 图 11, 图 11b)
    replace_paragraph_text(
        ps[127],
        "以下界面均取自 2026 年 12 月最新原型系统的真实运行画面：依次展示（1）会议待办拆解与不变量门控入口；"
        "（2）真实文档实战中零违背触发“单 Agent 快路径放行”的 C-MAV 拓扑；（3）命中不变量告警后自动拉起 "
        "Worker B + Zero-LLM OOXML 语义 Diff + Diff-Guided 视觉成对评审的多 Agent 升级核验界面。",
    )
    replace_paragraph_text(
        ps[129],
        "会议待办标签页保留“拆完先给人看”的核对机制：顶部提示拆出条数与来源方式，每条待办支持直接改写并回溯纪要原句；"
        "运行结束后由 post_risk_gate.py 实时投影 invariant-gate.v1 零参数体检徽章，清晰告知放行或升级原因。",
    )
    replace_paragraph_image(ps[130], V3_FIG / "d2_v3_minutes_gate.png", 5.77)
    replace_paragraph_text(ps[131], "图 10 Demo 2 会议待办：纪要拆解核对与零参数不变量门控入口")

    replace_paragraph_text(ps[132], "2. 真实文档实战：C-MAV v2.1 单 Agent 快路径放行")
    replace_paragraph_text(
        ps[133],
        "在“真实文档实战”标签页中，选定实跑任务 officeval_060（PPT 第 4 页图文比例重排，快路径运行 ovlive-abc0a08bad）："
        "Worker A（保真优先）首轮完成后，服务端零参数不变量门控检查全部通过（v=0，零违背），"
        "C-MAV 拓扑直接点亮“单 Agent 快路径直达交付”，跳过 Worker B 与成对评审，避免冗余 Token 消耗与评审漂移。",
    )
    replace_paragraph_image(ps[134], V3_FIG / "d2_v3_cmav_fastpath.png", 5.77)
    replace_paragraph_text(ps[135], "图 11 Demo 2 真实文档实战（快路径）：零违背 v=0 单 Agent 直接放行")

    # Insert 3.3.3 (图 11b) right after P135
    p_h3_b = insert_paragraph_after(ps[135], "3. 真实文档实战：C-MAV v2.1 异构多 Agent 升级核验", style=ps[132].style.name)
    p_desc_b = insert_paragraph_after(
        p_h3_b,
        "当同一任务命中不变量告警或显式升级核验（实跑运行 ovlive-e55bb3ef52）时，拓扑图清晰展开完整异构协同链路："
        "Worker A（保真优先）→ 不变量门触发升级 → Worker B（完备优先）独立补全 → Zero-LLM 深度 OOXML 语义 Diff "
        "定位差异 → Diff-Guided 视觉成对评审择优交付，下方同步展示交付文件与页面前后视觉对比。",
        style=ps[133].style.name,
    )
    insert_picture_with_caption_after(
        p_desc_b,
        V3_FIG / "d2_v3_cmav_escalate.png",
        "图 11b Demo 2 真实文档实战（多 Agent 升级）：Worker B 异构重构与 Diff-Guided 视觉成对评审",
        width_in=5.77,
        caption_ref=ps[135],
    )

    # 3.4 技术实现路径 (图 12 + P139..P144)
    replace_paragraph_image(ps[137], V3_FIG / "f06_demo2_tech_v3.png", 5.77)
    replace_paragraph_text(ps[138], "图 12 Demo 2 技术路径：两级确定性门控与 C-MAV v2.1 异构协同引擎")

    replace_paragraph_text(
        ps[139],
        "第一级门控（执行前 7 条拓扑准入，topology_admission.py）：在会议待办协同路径中，系统先通过 minutes_splitter.py "
        "拆出附原句的待办，再由服务端仅依据已校验事实依次检查 7 条确定性条件（独立分支数、人工门/副作用、委派收益声明、"
        "同结构同职能防伪并行、来源完整性、调用预算、时间预算），杜绝“有多少工作项就开多少 Agent”的盲目并行。",
    )
    replace_paragraph_text(
        ps[140],
        "核心算法一（执行后零超参数不变量升级门控，post_risk_gate.py · invariant-gate.v1）：针对传统多 Agent 路由依赖黑盒打分"
        "或脆弱小数权重的问题，本方案设计了完全零超参数、零 LLM 调用的客观二值不变量门控：设首轮单路产出 Y_A 的不变量违背数为 v(Y_A)，"
        "若 v(Y_A)=0 则直接走单 Agent 快路径放行；若 v(Y_A)≥1 则按 Fail-Closed 原则自动触发多 Agent 升级核验。"
        "在会议待办运行态检查 4 项服务端事实不变量：I01（分支回执全部通过采用门）、I02（前序原文核验无冲突或漏证）、"
        "I03（叙事对账无矛盾/过期/拒收）、I04（预算内收敛且无未覆盖需求）。",
    )
    replace_paragraph_text(
        ps[141],
        "OOXML 物理不变量体检（evaluate_ooxml_preservation_risk）：面向 Word/Excel/PPT 真实办公文档，纯 Python 标准库解析 "
        "ZIP/XML 档案实现零 LLM 结构体检，核查三项客观物理不变量：F01（交付目录非空且 OOXML 压缩包结构完整可解析）、"
        "F02（原有公式无归零、VBA 宏无丢失、图表无减少、长文档段落无严重塌缩）、F03（首轮单路在轮次上限内主动声明收敛）。"
        "Full-100 全集实证表明，仅 F01|F02 两项即可精准将 100 题切分为 69% 稳妥快路径与 31% 高危升级组，零任务 ID 硬编码。",
    )
    replace_paragraph_text(
        ps[142],
        "核心算法二（C-MAV v2.1 异构协同验证框架）：对照实验证实，经典多 Agent 范式（Homogeneous BoN、Plan-and-Execute、"
        "Actor-Critic）在复杂文档任务上普遍弱于强单 Agent（-1.68 至 -9.90 分），根因在于同质采样放大共模错误、计划拆分破坏跨页一致性、"
        "无差异引导的反思评审易产生覆盖退化。C-MAV v2.1 通过三层机制破解负收益：① 角色异构互补——Worker A（保真优先，"
        "最小侵入严守原公式/VBA/排版）与 Worker B（完备优先，从需求全覆视角独立重构）形成高多样性互补（Oracle 上限达 48.61）；",
    )
    replace_paragraph_text(
        ps[143],
        "② Zero-LLM 深度 OOXML 语义 Diff——不把庞大文档盲目丢给评委，而是先零 LLM 对比原件、Worker A 与 Worker B 的 XML 结构、"
        "单元格公式、表格段落、媒体与动画差异，生成紧凑精准的差异摘要；③ Diff-Guided 视觉成对评审（Visual Pairwise Judge）"
        "与单调采用门控（collaboration_review.py）——将差异清单连同渲染页面送入成对视觉评委择优，并经来源、依赖与保真校验后合入，"
        "确保升级只增不减、绝不静音覆盖有效成果。",
    )
    replace_paragraph_text(
        ps[144],
        "端到端投影与可视化：officeval_live_runtime.py 与 workflow_graph.py 将实时执行状态、不变量检查清单（F01–F03 / I01–I04）、"
        "双路差异高亮与渲染图统一投影为结构化快照，由前端 cmav-visualizer.tsx、officeval-showcase.tsx 与 todo-batch.tsx 实时呈现。",
    )

    # 3.5 创新点与亮点 (T14)
    replace_table_rows(
        ts[14],
        [
            [
                "零超参数不变量升级门控",
                "按工作项硬开多 Agent，或用黑盒 LLM 路由 / 人工调参小数权重决定是否升级",
                "纯服务端零 LLM 二值不变量（I01–I04 / F01–F03），无任何超参数与阈值调优；v=0 快路径放行，v≥1 按 Fail-Closed 触发升级",
            ],
            [
                "异构互补协同 C-MAV v2.1",
                "同质多次采样（BoN）、机械计划拆解（Plan-Exec）或简单反思循环（Actor-Critic），在复杂办公文档中反而产生 -1.68 至 -9.90 分负收益",
                "保真优先 Worker A + 完备优先 Worker B 异构互补打破共模错误，在 Full-100 与 UNSEEN80 上全面反超强单 Agent 与三类经典多 Agent 基线",
            ],
            [
                "Zero-LLM OOXML 语义 Diff + 差异引导视觉评审",
                "子任务结果直接拼接，或把整份长文档盲目交给评委导致评审漂移与隐性结构破坏",
                "先零 LLM 解析 ZIP/XML 锁定公式/VBA/图表/段落差异，再以差异清单引导视觉成对评审，并由单调采用门防止覆盖退化",
            ],
            [
                "“69% 快路径 + 31% 精准救场”算力经济学",
                "全量多 Agent 消耗 1.15×–1.24× 算力却换来质量下降，或一刀切单 Agent 在高难长任务上频繁零分",
                "Full-100 实测仅 0.66× Token 成本即反超强单 Agent +3.23 分（42.41 vs 39.18）；触发的 31 题平均 +12.93 分并救活 8/17 零分题",
            ],
            [
                "纪要协同与文档实战一体化低认知负荷",
                "纪要整理与复杂文档执行割裂，多 Agent 过程不可解释、每步反复打扰用户",
                "同一 Demo 2 工作台承接纪要拆待办与真实文档实战；仅在确认与人工门打扰，不变量体检与 7 节点 C-MAV 拓扑透明可核查",
            ],
        ],
    )

    # 3.6 用户体验指标 + Full-100 算法评测实证表与图表
    append_row_cloned(
        ts[15],
        [
            "Full-100 综合得分（0-Param Gate）",
            "OmegaUse-OfficeVal 100 题全集等权均分（锁模 deepseek-v4.1-flash）",
            "显著高于强单 Agent（39.18）且低于 1.0× Token",
            "实测 42.41（+3.23）@ 0.66× Token；UNSEEN80 达 43.25（+3.25 @ 0.64×）",
        ],
    )
    append_row_cloned(
        ts[15],
        [
            "Full-100 综合得分（C-MAV v2.1 全量）",
            "全量异构协同模式在 100 题与 >2h 长任务上的得分",
            "突破经典多 Agent 负收益并在长任务保持优势",
            "实测 42.83（+3.65），>2h 长任务 39.51（+4.17）；UNSEEN80 达 44.07（+4.08）",
        ],
    )
    append_row_cloned(
        ts[15],
        [
            "高危任务救场增益（31% 触发组）",
            "不变量门触发升级的 31 题相对于 Worker A 首轮的平均提分",
            "精准拦截零分与结构损坏案例",
            "实测 +12.93 分（21.04 → 33.97），17 道零分题救活 8 题（最高 +90.28 分）",
        ],
    )

    # Insert benchmark comparison table + 2 charts right before Chapter 4 (after T15 -> anchor is ps[146])
    # Note: T15 sits immediately after ps[146] ("（六）用户体验指标"). Let's place new paragraphs after T15 XML!
    p_after_t15_el = OxmlElement("w:p")
    ts[15]._tbl.addnext(p_after_t15_el)
    p_bench_intro = Paragraph(p_after_t15_el, ts[15]._parent)
    p_bench_intro.style = ps[127].style
    p_bench_intro.add_run(
        "表 15b OmegaUse-OfficeVal Full-100（n=100）及未见集 UNSEEN80（n=80）同条件评测对照"
        "（全程锁模 deepseek-v4.1-flash，thinking=enabled，沙箱 officeval-lab:noble-v2，官方黑盒 Office COM 评分）："
    ).bold = True

    bench_tbl = insert_table_after(
        p_bench_intro,
        ts[13],
        ["系统 / 策略", "多 Agent 触发率", "Full-100 均分（Δ vs Single）", "UNSEEN80 均分", "相对 Token 成本"],
        [
            ["homo_bon@20（同质多采样基线）", "100%", "29.28（-9.90）", "31.81（-8.18）", "0.96×（20.09M）"],
            ["plan_exec@20（计划-执行基线）", "100%", "31.94（-7.25）", "32.21（-7.78）", "1.15×（24.00M）"],
            ["actor_critic@20（反思循环基线）", "100%", "37.51（-1.68）", "37.89（-2.11）", "1.24×（25.92M）"],
            ["Single v2@14（强单 Agent 基线）", "0%", "39.18（0.00）", "39.99（0.00）", "1.00×（20.94M）"],
            ["0-Param Gate [F01|F02]（零参数门控）", "31%", "42.41（+3.23）", "43.25（+3.25）", "0.66×（13.87M）"],
            ["0-Param Gate [+F03]（含收敛不变量）", "49%", "42.47（+3.28）", "43.47（+3.48）", "0.76×（15.98M）"],
            ["C-MAV v2.1@20（全量异构协同）", "100%", "42.83（+3.65）", "44.07（+4.08）", "1.06×（22.19M）"],
            ["Oracle max(A,B)（异构多样性上限）", "100%", "48.61（+9.43）", "—", "1.06×（22.19M）"],
        ],
    )

    p_chart_anchor_el = OxmlElement("w:p")
    bench_tbl._tbl.addnext(p_chart_anchor_el)
    p_chart_anchor = Paragraph(p_chart_anchor_el, bench_tbl._parent)
    p_chart_anchor.style = ps[127].style
    p_chart_anchor.add_run(
        "注：300 次经典多 Agent 基线与 100 题 Single / 0-Param Gate / C-MAV 运行全部通过 model_lock_verified=true 校验；"
        "体验指标中“状态辨识时间”与 Demo 3 部分首次用户测试项测量工具已就绪，待人工实测回收样本。"
    )

    p_cap_c1 = insert_picture_with_caption_after(
        p_chart_anchor,
        V3_FIG / "chart_full100_leaderboard.png",
        "图 12b OmegaUse-OfficeVal Full-100 全量评测对比：零参数门控与 C-MAV v2.1 全面反超经典多 Agent 基线",
        width_in=5.77,
        caption_ref=ps[135],
    )
    insert_picture_with_caption_after(
        p_cap_c1,
        V3_FIG / "chart_gate_split_and_f04.png",
        "图 12c 零参数不变量门控 69% 快路径 vs 31% 精准救场分流实证（触发组平均 +12.93 分）",
        width_in=5.77,
        caption_ref=ps[135],
    )

    # ------------------------------------------------------------------
    # 4. Chapter 5 & Appendices A/B
    # ------------------------------------------------------------------
    set_cell_text(
        ts[21].rows[2].cells[3],
        "待办召回 3/3；Full-100 零参数门 42.41（+3.23 @ 0.66× Token），C-MAV v2.1 42.83（+3.65）",
    )
    replace_paragraph_text(
        ps[193],
        "原型系统自动化测试全面通过：包含 Demo 2 零参数不变量门控与闭环运行态 152 项单元与验收测试、"
        "后端 ruff 静态检查与前端 TypeScript（tsc --noEmit）类型检查全部通过。",
    )
    replace_paragraph_text(
        ps[194],
        "核心算法全量基准验证完成：OmegaUse-OfficeVal Full-100（100/100 有效）与三类经典多 Agent 基线（300/300 次运行）"
        "全部通过 model_lock_verified=true（deepseek-v4.1-flash 唯一锁模）审计，证据归档于 docs/evidence/。",
    )
    replace_paragraph_text(
        ps[196],
        "诚实性说明：目前 L4 首次用户全程用时、状态辨识时间、误解率及设计师独立判级一致率（≥85%）已完成受试页与量表准备，"
        "待后续真人用户测试回收样本，本文不将未回收的真人主观指标宣称为已实测。",
    )

    # Appendix A (T22)
    set_cell_text(ts[22].rows[1].cells[1], "本文全部架构图与流程图 PNG（含 v3.0 新增图位于 figures/v3/，HTML 源文件在 figures/src/）")
    append_row_cloned(
        ts[22],
        [
            "设计方案/figma/office-agent-v21-local/",
            "零额度本地高保真 Figma 生成包（3 页面 / 15 屏 / 21 变量，含 review.html 浏览器预览与 code.js 插件脚本）；云端可编辑链接 6MqWYuOMFMAuOBmaHMyIDm",
        ],
    )
    append_row_cloned(
        ts[22],
        [
            "设计方案/演示视频/",
            "新版三场景 1080p 高保真演示视频（Demo 1 单任务协作 / Demo 2 自适应执行与 C-MAV v2.1 / Demo 3 人机共驾与移动端）及录屏索引",
        ],
    )

    # Appendix B
    replace_paragraph_text(
        ps[200],
        "方式一（推荐 · 原生 Figma 矢量组件包）：直接访问云端设计稿 https://www.figma.com/design/6MqWYuOMFMAuOBmaHMyIDm "
        "（可在 Figma 中执行 File → Save local copy 导出 .fig 离线备份），或在本地打开 docs/设计方案/figma/office-agent-v21-local/review.html "
        "预览 15 张高保真界面，亦可在 Figma Desktop 中运行同目录 code.js 一键生成原生矢量图层。",
    )
    replace_paragraph_text(
        ps[201],
        "方式二（HTML 标注板导入）：在 Chrome 与 Figma 中安装 html.to.design 插件，打开 设计方案/prototype/ 下的 HTML 文件导入。",
    )
    replace_paragraph_text(ps[203], "华南理工大学 · 2026 年 12 月")

    doc.save(str(V3_DOCX))
    print(f"Saved {V3_DOCX} ({V3_DOCX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
