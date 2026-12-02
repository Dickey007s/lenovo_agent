"""Generate 4 publication-grade 300-DPI Chinese charts & architecture diagram for Demo 2 PPT."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

ASSETS = Path(__file__).resolve().parent / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# SCUT / Lenovo CAAI Royal-Blue Clean Infographic Palette
NAVY = "#003F87"
ROYAL = "#1E5BC6"
BLUE = "#2563EB"
SOFT_BLUE = "#EDF4FF"
BORDER_BLUE = "#B7D0F6"
GREEN = "#1F7A3E"
SOFT_GREEN = "#EAF7F0"
AMBER = "#C26D00"
SOFT_AMBER = "#FFF4E2"
RED = "#C62828"
SOFT_RED = "#FEECEC"
SLATE = "#475569"
MUTED = "#64748B"
LIGHT_GRAY = "#94A3B8"
GRID = "#E2E8F0"


def make_full100_leaderboard() -> None:
    items = [
        ("Paper LLM #1 (GLM-5.2)", 17.91, LIGHT_GRAY, "17.91"),
        ("Human 初级员工基线", 27.79, LIGHT_GRAY, "27.79  ($6.86/题)"),
        ("Homo-BoN@20 (经典多Agent)", 29.28, RED, "29.28  (-9.90 · 0.96×)"),
        ("WorkFactory SOTA (同模型)", 31.43, LIGHT_GRAY, "31.43"),
        ("Plan-Execute@20 (经典多Agent)", 31.94, RED, "31.94  (-7.25 · 1.15×)"),
        ("Actor-Critic@20 (经典多Agent)", 37.51, RED, "37.51  (-1.68 · 1.24×)"),
        ("Single v2@14 (强单Agent参考)", 39.18, SLATE, "39.18  (1.00× 基准)"),
        ("结构规则门控 [F01|F02] (31%)", 42.41, ROYAL, "42.41  (+3.23 · 0.66×)"),
        ("C-MAV v2.1@20 (全量3-Agent)", 42.83, BLUE, "42.83  (+3.65 · 1.06×)"),
        ("C+ 落地门控 [+F04a|F04b] (35%)", 44.37, GREEN, "44.37  (+5.18 · 0.69×)"),
        ("Oracle max(A,B) (异质理论上限)", 48.61, AMBER, "48.61  (+9.43 · p<0.001)"),
    ]
    labels = [x[0] for x in items]
    vals = [x[1] for x in items]
    colors = [x[2] for x in items]
    annots = [x[3] for x in items]

    fig, ax = plt.subplots(figsize=(8.4, 5.1), dpi=300)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")

    y = np.arange(len(items))
    bars = ax.barh(y, vals, height=0.64, color=colors, edgecolor="none", zorder=3)
    # Highlight Oracle with hatched style
    bars[-1].set_facecolor("#FFF4E2")
    bars[-1].set_edgecolor(AMBER)
    bars[-1].set_linewidth(1.5)
    bars[-1].set_hatch("///")

    ax.axvline(39.18, color=SLATE, linestyle="--", linewidth=1.2, alpha=0.75, zorder=2)
    ax.text(39.4, 0.2, "强单Agent参考线 39.18", color=SLATE, fontsize=8.5, fontweight="bold")

    for idx, (bar, txt, col) in enumerate(zip(bars, annots, colors, strict=True)):
        w = bar.get_width()
        fw = "bold" if idx >= 6 else "normal"
        tc = col if idx in (2, 4, 5, 7, 8, 9, 10) else SLATE
        ax.text(w + 0.6, bar.get_y() + bar.get_height() / 2, txt, va="center", ha="left", fontsize=9.2, fontweight=fw, color=tc)

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9.8, color="#1E293B")
    for tick_idx, tick in enumerate(ax.get_yticklabels()):
        if tick_idx in (7, 8, 9):
            tick.set_fontweight("bold")
            tick.set_color(NAVY if tick_idx != 9 else GREEN)
        elif tick_idx in (2, 4, 5):
            tick.set_color("#991B1B")

    ax.set_xlim(0, 67.0)
    ax.set_xlabel("OmegaUse-OfficeVal Full-100 等权均分 (n = 100 · DeepSeek-V4.1-Flash 锁死)", fontsize=9.8, color=NAVY, fontweight="bold", labelpad=6)
    ax.grid(axis="x", color=GRID, linestyle="-", linewidth=0.7, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(axis="x", colors=MUTED, labelsize=9)

    plt.tight_layout(pad=0.6)
    fig.savefig(ASSETS / "chart_full100_leaderboard.png", dpi=300, facecolor="white")
    plt.close(fig)


def _rbox(ax, x, y, w, h, fc, ec, lw=1.3, r=0.14, zorder=3):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.02,rounding_size={r}",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def _badge(ax, cx, cy, num, fc=ROYAL, r=0.18, zorder=5):
    c = Circle((cx, cy), r, facecolor=fc, edgecolor="white", linewidth=1.2, zorder=zorder)
    ax.add_patch(c)
    ax.text(cx, cy, str(num), color="white", fontsize=8.8, fontweight="bold", ha="center", va="center", zorder=zorder + 1)


def _arrow(ax, x1, y1, x2, y2, col=ROYAL, lw=1.6, ls="-", zorder=4):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=5.5,head_width=3.2",
        color=col, linewidth=lw, linestyle=ls, zorder=zorder,
    )
    ax.add_patch(arr)


def make_cmav_architecture() -> None:
    fig, ax = plt.subplots(figsize=(12.2, 4.75), dpi=300)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_xlim(0, 12.2)
    ax.set_ylim(0, 4.75)
    ax.axis("off")

    # ---- TOP ROW: Stage 1 -> Stage 2 -> Stage 3 -> Fast Path ----
    # Stage 1
    _rbox(ax, 0.15, 2.75, 2.55, 1.72, SOFT_BLUE, BORDER_BLUE, lw=1.4)
    _badge(ax, 0.45, 4.24, "1", ROYAL)
    ax.text(0.72, 4.24, "输入扫描与双契约", fontsize=10.5, fontweight="bold", color=NAVY, va="center")
    ax.text(0.32, 3.74, "• Python 预扫描 /input 指纹 Φ(X)", fontsize=8.4, color="#1E293B")
    ax.text(0.32, 3.42, "  公式 / 图表 / VBA / 页数 / 表格", fontsize=8.1, color=MUTED)
    ax.text(0.32, 3.06, "• 固定 Prompt 拆解 C+ 目标与 C- 保真", fontsize=8.4, color="#1E293B")

    # Stage 2
    _rbox(ax, 3.12, 2.75, 2.75, 1.72, "#FFFFFF", ROYAL, lw=1.5)
    _badge(ax, 3.42, 4.24, "2", ROYAL)
    ax.text(3.69, 4.24, "Worker A 保真试探", fontsize=10.5, fontweight="bold", color=NAVY, va="center")
    ax.text(3.29, 3.74, "• STRAT_A 原位微创编辑（独立沙箱）", fontsize=8.4, color="#1E293B")
    ax.text(3.29, 3.42, "• LibreOffice 实时渲染 PNG 视觉自检", fontsize=8.4, color="#1E293B")
    ax.text(3.29, 3.06, "• 写后自动跑结构差分告警闭环修复", fontsize=8.4, color=MUTED)

    # Stage 3 (Rule Gate)
    _rbox(ax, 6.30, 2.75, 2.75, 1.72, "#F8FAFC", NAVY, lw=1.6)
    _badge(ax, 6.60, 4.24, "3", NAVY)
    ax.text(6.87, 4.24, "确定性结构规则门控", fontsize=10.5, fontweight="bold", color=NAVY, va="center")
    ax.text(6.47, 3.74, "F01 交付有效 · ZIP/XML 可解析", fontsize=8.3, color="#1E293B")
    ax.text(6.47, 3.42, "F02 结构保真 · 公式/图表/VBA/段落", fontsize=8.3, color="#1E293B")
    ax.text(6.47, 3.06, "F04 有效改动 · 非原样拷贝/格式一致", fontsize=8.3, color=ROYAL, fontweight="bold")

    # Fast Path (Top Right)
    _rbox(ax, 9.52, 2.75, 2.52, 1.72, SOFT_GREEN, GREEN, lw=1.6)
    _badge(ax, 9.82, 4.24, "A", GREEN)
    ax.text(10.09, 4.24, "单 Agent 快路径直出", fontsize=10.3, fontweight="bold", color=GREEN, va="center")
    ax.text(9.69, 3.72, "v(Y_A) = 0（65%–69% 任务）", fontsize=8.6, fontweight="bold", color=GREEN)
    ax.text(9.69, 3.38, "• 直接交付 Y* = Y_A", fontsize=8.4, color="#1E293B")
    ax.text(9.69, 3.06, "• 省去 31%–34% 算力且免误改", fontsize=8.3, color="#1E293B")

    _arrow(ax, 2.72, 3.60, 3.10, 3.60, ROYAL)
    _arrow(ax, 5.89, 3.60, 6.28, 3.60, ROYAL)
    _arrow(ax, 9.07, 3.60, 9.50, 3.60, GREEN, lw=1.8)
    ax.text(9.28, 3.82, "v=0", fontsize=8.5, fontweight="bold", color=GREEN, ha="center")

    # ---- BOTTOM ROW: Stage 4 (3-Agent Heterogeneous Escalation) ----
    _rbox(ax, 0.15, 0.18, 11.89, 2.02, "#FFFDF9", AMBER, lw=1.4, r=0.16, zorder=1)
    ax.text(0.36, 1.98, "路径 B：v(Y_A) >= 1（31%–35% 高危任务）动态扩编为 3-Agent 异质协同核验", fontsize=9.6, fontweight="bold", color=AMBER, va="center", zorder=3)

    # Down arrow from Stage 3 to Stage 4
    _arrow(ax, 7.67, 2.73, 7.67, 2.22, AMBER, lw=1.9)
    ax.text(8.42, 2.47, "v >= 1 触发升级", fontsize=8.5, fontweight="bold", color=AMBER, ha="center", va="center")

    # 4A Worker B
    _rbox(ax, 0.34, 0.34, 2.62, 1.42, "#FFFFFF", AMBER, lw=1.3)
    _badge(ax, 0.62, 1.54, "4A", AMBER)
    ax.text(0.88, 1.54, "Worker B 完整重解", fontsize=9.6, fontweight="bold", color="#92400E", va="center")
    ax.text(0.49, 1.10, "• STRAT_B 完整优先（独立沙箱）", fontsize=8.1, color="#1E293B")
    ax.text(0.49, 0.80, "• 补全 C+ 遗漏页/表/公式/媒体", fontsize=8.1, color="#1E293B")
    ax.text(0.49, 0.50, "• 与原稿 X、候补 Y_A 物理隔离", fontsize=8.0, color=MUTED)

    # 4B Deep OOXML Diff
    _rbox(ax, 3.34, 0.34, 2.76, 1.42, SOFT_BLUE, BORDER_BLUE, lw=1.3)
    _badge(ax, 3.62, 1.54, "4B", ROYAL)
    ax.text(3.88, 1.54, "Deep OOXML 语义差异", fontsize=9.6, fontweight="bold", color=NAVY, va="center")
    ax.text(3.49, 1.10, "• 解析 Excel 公式 / 图表 <c:f> 引用", fontsize=8.1, color="#1E293B")
    ax.text(3.49, 0.80, "• 逐页 SHA-1 锁定 PPT 变动页码", fontsize=8.1, color="#1E293B")
    ax.text(3.49, 0.50, "• 输出结构差账本 + 靶向渲染清单", fontsize=8.0, color=ROYAL, fontweight="bold")

    # 4C Judge
    _rbox(ax, 6.48, 0.34, 2.74, 1.42, "#FFFFFF", ROYAL, lw=1.3)
    _badge(ax, 6.76, 1.54, "4C", ROYAL)
    ax.text(7.02, 1.54, "对称盲评视觉裁判", fontsize=9.6, fontweight="bold", color=NAVY, va="center")
    ax.text(6.63, 1.10, "• 只读挂载 /input, /cand_a, /cand_b", fontsize=8.1, color="#1E293B")
    ax.text(6.63, 0.80, "• 三图同屏 + 可选 1 轮对称探针", fontsize=8.1, color="#1E293B")
    ax.text(6.63, 0.50, "• 优先级: 有效 > 探针/视觉 > 告警", fontsize=8.0, color=MUTED)

    # 4D Replay Gate & Final Delivery
    _rbox(ax, 9.60, 0.34, 2.26, 1.42, SOFT_GREEN, GREEN, lw=1.4)
    _badge(ax, 9.88, 1.54, "Y*", GREEN)
    ax.text(10.14, 1.54, "防退化微修与交付", fontsize=9.5, fontweight="bold", color=GREEN, va="center")
    ax.text(9.75, 1.10, "• 允许反驳盲审误报", fontsize=8.1, color="#1E293B")
    ax.text(9.75, 0.80, "• 复测不降分才采纳", fontsize=8.1, color="#1E293B")
    ax.text(9.75, 0.50, "• 35% 难题暴涨 +17.04", fontsize=8.1, color=GREEN, fontweight="bold")

    _arrow(ax, 2.98, 1.05, 3.32, 1.05, AMBER)
    _arrow(ax, 6.12, 1.05, 6.46, 1.05, ROYAL)
    _arrow(ax, 9.24, 1.05, 9.58, 1.05, GREEN)

    # Dashed reference feed from WA -> 4B
    _arrow(ax, 4.50, 2.73, 4.50, 1.78, LIGHT_GRAY, lw=1.2, ls="--")
    ax.text(4.58, 2.47, "只读入池 Y_A", fontsize=7.8, color=MUTED, va="center")

    plt.tight_layout(pad=0.2)
    fig.savefig(ASSETS / "chart_cmav_architecture.png", dpi=300, facecolor="white")
    plt.close(fig)


def make_gate_split_and_f04() -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 4.85), dpi=300, gridspec_kw={"width_ratios": [1.05, 1.15]})
    fig.patch.set_facecolor("white")

    # Left: 65% vs 35% Split
    ax1.set_facecolor("white")
    groups = ["v = 0 健康稿\n(65 题 · 65%)", "v >= 1 告警稿\n(35 题 · 35%)"]
    wa_vals = [48.04, 20.51]
    sg_vals = [45.44, 27.57]
    cm_vals = [45.68, 37.54]
    x = np.arange(len(groups))
    w = 0.25

    b1 = ax1.bar(x - w, wa_vals, w, label="Worker A (保真)", color=ROYAL, zorder=3)
    b2 = ax1.bar(x, sg_vals, w, label="Single v2@14", color=LIGHT_GRAY, zorder=3)
    b3 = ax1.bar(x + w, cm_vals, w, label="C-MAV v2.1 (3-Agent)", color=AMBER, zorder=3)

    for bars in (b1, b2, b3):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.9, f"{h:.1f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#1E293B")

    ax1.annotate("强行多Agent\n反跌 -2.36", xy=(0 + w, 48.8), xytext=(0.14, 55.2),
                 ha="center", fontsize=8.3, fontweight="bold", color=RED,
                 arrowprops=dict(arrowstyle="->", color=RED, lw=1.2))
    ax1.annotate("3-Agent 救场\n暴涨 +17.04!\n(救活11/20零分)", xy=(1 + w, 40.8), xytext=(1.02, 48.8),
                 ha="center", fontsize=8.3, fontweight="bold", color=GREEN,
                 arrowprops=dict(arrowstyle="->", color=GREEN, lw=1.2))

    ax1.set_xticks(x)
    ax1.set_xticklabels(groups, fontsize=9.2, fontweight="bold", color=NAVY)
    ax1.set_ylim(0, 68)
    ax1.set_ylabel("等权均分", fontsize=9.2, fontweight="bold", color=NAVY)
    ax1.set_title("65% vs 35% 两极分化铁证", fontsize=10.5, fontweight="bold", color=NAVY, pad=8)
    ax1.grid(axis="y", color=GRID, linewidth=0.7, zorder=0)
    ax1.legend(loc="upper center", ncol=3, fontsize=7.2, frameon=True, facecolor="white", edgecolor=GRID, handlelength=1.2, columnspacing=0.8)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right: Pareto Quality vs Cost
    ax2.set_facecolor("white")
    pts = [
        ("Homo-BoN\n29.28", 0.96, 29.28, RED, (8, -6)),
        ("Plan-Exec\n31.94", 1.15, 31.94, RED, (-28, -22)),
        ("Actor-Critic\n37.51", 1.24, 37.51, RED, (-44, -22)),
        ("Single v2\n39.18", 1.00, 39.18, SLATE, (8, -14)),
        ("C-MAV 100%\n42.83", 1.06, 42.83, BLUE, (-18, 10)),
        ("[F01|F02]\n42.41", 0.66, 42.41, ROYAL, (-4, -26)),
        ("+F04a\n43.60", 0.67, 43.60, ROYAL, (10, -8)),
        ("+F04a|F04b\n44.37 @ 0.69×", 0.69, 44.37, GREEN, (10, 6)),
    ]
    for name, cx, cy, col, (dx, dy) in pts:
        mk = "*" if "F04a|F04b" in name else "o"
        sz = 190 if mk == "*" else 65
        ax2.scatter([cx], [cy], color=col, s=sz, marker=mk, zorder=5, edgecolors="white", linewidths=0.8)
        ax2.annotate(name, (cx, cy), xytext=(dx, dy), textcoords="offset points",
                     fontsize=7.9, fontweight="bold" if col in (GREEN, ROYAL, BLUE) else "normal", color=col)

    # Pareto highlight zone
    ax2.axvspan(0.58, 0.78, ymin=0.65, ymax=0.98, color=SOFT_GREEN, alpha=0.45, zorder=1)
    ax2.text(0.68, 46.2, "高分低耗帕累托区", ha="center", fontsize=8.2, fontweight="bold", color=GREEN)

    ax2.set_xlim(0.56, 1.32)
    ax2.set_ylim(27, 47.5)
    ax2.set_xlabel("相对 Token 算力消耗 (以 Single v2 = 1.00×)", fontsize=9.0, fontweight="bold", color=NAVY)
    ax2.set_ylabel("Full-100 等权均分", fontsize=9.0, fontweight="bold", color=NAVY)
    ax2.set_title("质量-算力帕累托前沿 (越左上越优)", fontsize=10.5, fontweight="bold", color=NAVY, pad=8)
    ax2.grid(color=GRID, linewidth=0.7, zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(pad=0.7)
    fig.savefig(ASSETS / "chart_gate_split_and_f04.png", dpi=300, facecolor="white")
    plt.close(fig)


def make_generalization_breakdown() -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 4.85), dpi=300)
    fig.patch.set_facecolor("white")

    # Left: Split generalization
    ax1.set_facecolor("white")
    panels = ["FIX20\n(Dev·20)", "HOLDOUT20\n(未见·20)", "REMAIN60\n(未见·60)", "UNSEEN80\n(零调参·80)"]
    s_v = [35.95, 41.01, 39.65, 39.99]
    g_v = [39.09, 48.52, 41.49, 43.25]
    c_v = [37.87, 45.29, 43.67, 44.07]
    f4_v = [39.09, 48.52, 44.74, 45.69]
    x = np.arange(len(panels))
    w = 0.20

    ax1.bar(x - 1.5 * w, s_v, w, label="Single v2", color=LIGHT_GRAY, zorder=3)
    ax1.bar(x - 0.5 * w, g_v, w, label="[F01|F02]", color=ROYAL, zorder=3)
    ax1.bar(x + 0.5 * w, c_v, w, label="C-MAV 100%", color=BLUE, zorder=3)
    b4 = ax1.bar(x + 1.5 * w, f4_v, w, label="+F04a|F04b", color=GREEN, zorder=3)

    for bar in b4:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.7, f"{h:.1f}", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color=GREEN)

    ax1.set_xticks(x)
    ax1.set_xticklabels(panels, fontsize=8.3, fontweight="bold", color=NAVY)
    ax1.set_ylim(20, 54)
    ax1.set_ylabel("等权均分", fontsize=9.0, fontweight="bold", color=NAVY)
    ax1.set_title("跨面板泛化：UNSEEN80 增益更高", fontsize=10.2, fontweight="bold", color=NAVY, pad=8)
    ax1.grid(axis="y", color=GRID, linewidth=0.7, zorder=0)
    ax1.legend(loc="upper left", fontsize=7.5, ncol=2, frameon=True, facecolor="white", edgecolor=GRID)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Right: File types
    ax2.set_facecolor("white")
    ftypes = ["PPT\n(n=27)", "Excel\n(n=22)", "Word\n(n=33)", "多文件/PDF\n(n=18)"]
    pe_f = [40.02, 32.38, 24.32, 33.25]
    sg_f = [40.61, 43.97, 40.40, 28.96]
    gt_f = [44.18, 45.46, 41.13, 38.40]
    cm_f = [49.84, 45.92, 40.45, 32.90]
    x2 = np.arange(len(ftypes))

    ax2.bar(x2 - 1.5 * w, pe_f, w, label="Plan-Exec", color=RED, alpha=0.85, zorder=3)
    ax2.bar(x2 - 0.5 * w, sg_f, w, label="Single v2", color=LIGHT_GRAY, zorder=3)
    ax2.bar(x2 + 0.5 * w, gt_f, w, label="规则门控", color=ROYAL, zorder=3)
    ax2.bar(x2 + 1.5 * w, cm_f, w, label="C-MAV v2.1", color=GREEN, zorder=3)

    ax2.annotate("+9.23", xy=(0 + 1.5 * w, 49.84), xytext=(0 + 1.5 * w, 52.0), ha="center", fontsize=8.3, fontweight="bold", color=GREEN)
    ax2.annotate("崩至24.3", xy=(2 - 1.5 * w, 24.32), xytext=(2 - 1.5 * w, 26.8), ha="center", fontsize=7.8, fontweight="bold", color=RED)
    ax2.annotate("+9.44", xy=(3 + 0.5 * w, 38.40), xytext=(3 + 0.5 * w, 41.0), ha="center", fontsize=8.3, fontweight="bold", color=ROYAL)

    ax2.set_xticks(x2)
    ax2.set_xticklabels(ftypes, fontsize=8.5, fontweight="bold", color=NAVY)
    ax2.set_ylim(15, 56)
    ax2.set_title("按文档类型对比 (Full-100)", fontsize=10.2, fontweight="bold", color=NAVY, pad=8)
    ax2.grid(axis="y", color=GRID, linewidth=0.7, zorder=0)
    ax2.legend(loc="upper right", fontsize=7.5, ncol=2, frameon=True, facecolor="white", edgecolor=GRID)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.tight_layout(pad=0.7)
    fig.savefig(ASSETS / "chart_generalization_breakdown.png", dpi=300, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    make_full100_leaderboard()
    make_cmav_architecture()
    make_gate_split_and_f04()
    make_generalization_breakdown()
    print("ALL_4_CHARTS_GENERATED_OK")
