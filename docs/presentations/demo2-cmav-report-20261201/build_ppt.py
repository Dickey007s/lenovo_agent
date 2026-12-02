"""Build 19-slide Demo 2 Reporting PPTX from official SCUT Quarterly Template (0716-v2.pptx)."""

from __future__ import annotations

from copy import deepcopy
from io import BytesIO
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from editable_diagrams import build_editable_slide09, build_editable_slide11, build_editable_slide15

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ASSETS = HERE / "assets"
FIGURES = REPO / "docs/设计方案/figures"
BRAIN = Path(r"C:\Users\73811\.gemini\antigravity\brain\0148f671-be72-4c96-806a-10420c6b5c98")
TEMPLATE = REPO / "docs/final-reference/0716-v2.pptx"
OUTPUT_PPTX = HERE / "办公Agent-Demo2自适应执行与C-MAV架构汇报-20261201.pptx"

# Palette matching 0716-v2.pptx + user's clean royal-blue infographic slides
C_NAVY = RGBColor(0x00, 0x3F, 0x87)
C_DARK = RGBColor(0x0B, 0x3D, 0x87)
C_ROYAL = RGBColor(0x1E, 0x5B, 0xC6)
C_BLUE = RGBColor(0x25, 0x63, 0xEB)
C_SOFT_BLUE = RGBColor(0xF3, 0xF8, 0xFF)
C_PALE_BLUE = RGBColor(0xE8, 0xF1, 0xFD)
C_BORDER = RGBColor(0xC5, 0xD9, 0xF6)
C_INK = RGBColor(0x1E, 0x29, 0x3B)
C_MUTED = RGBColor(0x5B, 0x6B, 0x82)
C_GRAY = RGBColor(0x94, 0xA3, 0xB8)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_GREEN = RGBColor(0x1F, 0x7A, 0x3E)
C_SOFT_GREEN = RGBColor(0xEA, 0xF7, 0xF0)
C_BORDER_GREEN = RGBColor(0xA7, 0xDF, 0xBC)
C_AMBER = RGBColor(0xB4, 0x53, 0x09)
C_SOFT_AMBER = RGBColor(0xFF, 0xF6, 0xE5)
C_BORDER_AMBER = RGBColor(0xF5, 0xCE, 0x8E)
C_RED = RGBColor(0xB9, 0x1C, 0x1C)
C_SOFT_RED = RGBColor(0xFE, 0xEE, 0xEE)
C_BORDER_RED = RGBColor(0xF5, 0xB8, 0xB8)

FONT = "Microsoft YaHei"


def clone_shape(src_slide, src_shape, dst_slide):
    node = deepcopy(src_shape._element)
    for blip in node.iter(qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        if rid:
            img_part = src_slide.part.related_part(rid)
            _, new_rid = dst_slide.part.get_or_add_image_part(BytesIO(img_part.blob))
            blip.set(qn("r:embed"), new_rid)
    for props in node.iter(qn("p:cNvPr")):
        props.set("id", str(dst_slide.shapes._next_shape_id))
    dst_slide.shapes._spTree.insert_element_before(node, "p:extLst")
    return dst_slide.shapes[-1]


def set_shape_text(shape, text: str, *, size_pt: float | None = None, color: RGBColor | None = None, bold: bool | None = None, align=None):
    tf = shape.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    orig_rpr = deepcopy(p.runs[0]._r.rPr) if (p.runs and p.runs[0]._r.rPr is not None) else None
    p.clear()
    if align is not None:
        p.alignment = align
    r = p.add_run()
    r.text = text
    if orig_rpr is not None:
        r._r.insert(0, orig_rpr)
    r.font.name = FONT
    if size_pt is not None:
        r.font.size = Pt(size_pt)
    if color is not None:
        r.font.color.rgb = color
    if bold is not None:
        r.font.bold = bold
    for extra in list(tf.paragraphs)[1:]:
        tf._txBody.remove(extra._p)


def add_box(slide, x, y, w, h, *, fill=C_WHITE, border=C_BORDER, border_pt=1.0, radius=0.06, shape_type=MSO_SHAPE.ROUNDED_RECTANGLE):
    sh = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_pt)
    else:
        sh.line.fill.background()
    if shape_type == MSO_SHAPE.ROUNDED_RECTANGLE and sh.adjustments:
        sh.adjustments[0] = radius
    sh.shadow.inherit = False
    return sh


def add_text(slide, x, y, w, h, text: str, *, size=12, color=C_INK, bold=False, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, line_spacing=1.22):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_bullets(slide, x, y, w, h, items: list[tuple[str, str]], *, size=11.5, title_color=C_DARK, body_color=C_INK, spacing=5):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for idx, (head, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(spacing)
        p.line_spacing = 1.2
        if head:
            r1 = p.add_run()
            r1.text = f"• {head}"
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = title_color
            if body:
                r2 = p.add_run()
                r2.text = body
                r2.font.name = FONT
                r2.font.size = Pt(size)
                r2.font.bold = False
                r2.font.color.rgb = body_color
        else:
            r2 = p.add_run()
            r2.text = f"• {body}"
            r2.font.name = FONT
            r2.font.size = Pt(size)
            r2.font.color.rgb = body_color
    return tb


def add_badge(slide, cx, cy, label: str, *, diameter=0.34, fill=C_ROYAL, size=11):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - diameter / 2), Inches(cy - diameter / 2), Inches(diameter), Inches(diameter))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    sh.shadow.inherit = False
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = C_WHITE
    return sh


def fit_picture(slide, img_path: Path, x, y, max_w, max_h, *, frame=True, border=C_BORDER):
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = iw / ih
    if max_w / max_h > ratio:
        h = max_h
        w = h * ratio
    else:
        w = max_w
        h = w / ratio
    px = x + (max_w - w) / 2
    py = y + (max_h - h) / 2
    if frame:
        add_box(slide, px - 0.04, py - 0.04, w + 0.08, h + 0.08, fill=C_WHITE, border=border, border_pt=1.0, radius=0.03)
    slide.shapes.add_picture(str(img_path), Inches(px), Inches(py), width=Inches(w), height=Inches(h))
    return px, py, w, h


def add_subtitle(slide, text: str):
    add_box(slide, 0.44, 1.05, 0.08, 0.30, fill=C_ROYAL, border=None, radius=0.0, shape_type=MSO_SHAPE.RECTANGLE)
    add_text(slide, 0.60, 1.00, 12.2, 0.40, text, size=15.5, color=C_DARK, bold=True)


def add_bottom_callout(slide, lead: str, body: str, page_num: int):
    add_box(slide, 0.44, 6.56, 12.45, 0.58, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.0, radius=0.18)
    add_badge(slide, 0.78, 6.85, "✓", diameter=0.30, fill=C_ROYAL, size=11)
    tb = slide.shapes.add_textbox(Inches(1.02), Inches(6.66), Inches(11.35), Inches(0.38))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r1 = p.add_run()
    r1.text = f"{lead}："
    r1.font.name = FONT
    r1.font.size = Pt(12)
    r1.font.bold = True
    r1.font.color.rgb = C_NAVY
    r2 = p.add_run()
    r2.text = body
    r2.font.name = FONT
    r2.font.size = Pt(11.5)
    r2.font.color.rgb = C_INK
    add_text(slide, 12.30, 7.16, 0.65, 0.24, f"{page_num:02d}", size=10, color=C_MUTED, bold=True, align=PP_ALIGN.RIGHT)


def add_content_slide(prs, tpl, title: str, subtitle: str):
    blank_layout = prs.slide_layouts[6]  # Blank
    sl = prs.slides.add_slide(blank_layout)
    # Clean white background
    bg = sl.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_WHITE
    # Clone exact top gradient header + SCUT logo Group 12 from Slide 35 of 0716-v2.pptx
    src_chrome = tpl.slides[34]
    clone_shape(src_chrome, src_chrome.shapes[5], sl)
    # White title on dark-blue banner (kept inside x=0.44..8.60 so it stays on deep-blue zone)
    add_text(sl, 0.44, 0.16, 8.30, 0.56, title, size=22, color=C_WHITE, bold=True, valign=MSO_ANCHOR.MIDDLE)
    add_subtitle(sl, subtitle)
    return sl


def add_cover_slide(prs, tpl):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    src = tpl.slides[0]
    for sh in src.shapes:
        cloned = clone_shape(src, sh, sl)
        if not cloned.has_text_frame:
            continue
        t = cloned.text.strip()
        if "进展汇报" in t or "季度汇报" in t:
            set_shape_text(cloned, "AI Agent 交互研究 · Demo 2 专项汇报", size_pt=40, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER)
        elif "2025年" in t:
            set_shape_text(cloned, "2026年12月1日", size_pt=22, color=C_NAVY, bold=True, align=PP_ALIGN.CENTER)
        elif "单位" in t:
            set_shape_text(cloned, "单位：华南理工大学 未来技术学院", size_pt=24, color=C_NAVY, bold=True, align=PP_ALIGN.CENTER)
        elif "汇报人" in t:
            set_shape_text(cloned, "汇报人：刘琦教授团队", size_pt=24, color=C_NAVY, bold=True, align=PP_ALIGN.CENTER)
    return sl


def add_divider_slide(prs, tpl, active_idx: int | None):
    """Clone Slide 2 (过渡页) from 0716-v2.pptx and render 3 crisp outline items."""
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    bg = sl.background
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_WHITE
    src = tpl.slides[1]
    # Clone only non-item decorative chrome: 0 (emblem), 1 (blue poly), 2 (corner), 3 (navy poly), 7 (white SCUT logo), 8 (提纲), 9 (underline)
    for idx in (0, 1, 2, 3, 7, 8, 9):
        clone_shape(src, src.shapes[idx], sl)

    sections = [
        ("01", "痛点与实证：为什么经典多 Agent 反而更差？"),
        ("02", "核心算法：C-MAV v2.1 异质协同与结构规则门控"),
        ("03", "Demo 2 闭环落地：交互流程与真实系统实景"),
    ]
    y_start = 2.65
    for i, (num, label) in enumerate(sections, 1):
        y = y_start + (i - 1) * 1.25
        is_active = (active_idx is None) or (active_idx == i)
        num_col = C_NAVY if is_active else C_GRAY
        txt_col = C_NAVY if is_active else C_GRAY
        if active_idx == i:
            add_box(sl, 1.18, y - 0.10, 10.70, 0.88, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.2, radius=0.14)
        add_text(sl, 1.42, y + 0.02, 1.10, 0.65, num, size=32, color=num_col, bold=True)
        add_text(sl, 2.45, y + 0.08, 9.20, 0.62, label, size=24, color=txt_col, bold=is_active)
        if i < len(sections):
            add_box(sl, 1.42, y + 0.96, 10.10, 0.015, fill=RGBColor(0xD5, 0xDF, 0xEC), border=None, shape_type=MSO_SHAPE.RECTANGLE)
    return sl


def build_deck() -> None:
    tpl = Presentation(str(TEMPLATE))
    prs = Presentation()
    prs.slide_width = tpl.slide_width
    prs.slide_height = tpl.slide_height

    # =========================================================================
    # Slide 1: Cover
    # =========================================================================
    add_cover_slide(prs, tpl)

    # =========================================================================
    # Slide 2: Global TOC (提纲)
    # =========================================================================
    add_divider_slide(prs, tpl, active_idx=None)

    # =========================================================================
    # Slide 3: Section 01 Divider
    # =========================================================================
    add_divider_slide(prs, tpl, active_idx=1)

    # =========================================================================
    # Slide 4: 全局定位 — Demo 2 的核心问题与自适应思路（仅保留 Demo 2）
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "全局定位：Demo 2 的核心问题与自适应思路",
        "聚焦单个办公任务的自适应调度，用客观结构规则回答“何时单 Agent 直出、何时多 Agent 救场”",
    )
    # Left column: Problem Definition — Why not one-size-fits-all?
    add_box(sl, 0.44, 1.52, 5.85, 4.70, fill=C_WHITE, border=C_BORDER, border_pt=1.2, radius=0.06)
    add_text(sl, 0.66, 1.64, 5.42, 0.34, "问题定义：为什么不能“一刀切”？", size=14.5, color=C_NAVY, bold=True)

    # Task granularity strip
    add_box(sl, 0.66, 2.06, 5.41, 0.80, fill=C_PALE_BLUE, border=C_ROYAL, border_pt=1.2, radius=0.08)
    add_text(sl, 0.82, 2.12, 5.10, 0.24, "Demo 2 任务粒度（单个办公任务端到端交付）", size=11.5, color=C_ROYAL, bold=True)
    add_text(sl, 0.82, 2.38, 5.10, 0.42, "每个待办即一个独立真实文档任务（Word / Excel / PPT），在隔离沙箱内完成修改并输出成品。", size=10.2, color=C_INK, line_spacing=1.15)

    # Single-agent bottleneck card
    add_box(sl, 0.66, 2.98, 5.41, 1.48, fill=C_SOFT_RED, border=C_BORDER_RED, border_pt=1.0, radius=0.08)
    add_badge(sl, 0.94, 3.24, "1", diameter=0.30, fill=C_RED, size=10.5)
    add_text(sl, 1.18, 3.08, 4.72, 0.30, "全用单 Agent 的瓶颈：难题漏项且易破坏原稿", size=12.0, color=C_RED, bold=True)
    add_text(sl, 0.82, 3.44, 5.10, 0.94, "面对复杂多表公式、跨页排版或长周期文档编辑，单一策略容易漏做显式目标，或在修改中隐性破坏原稿公式、图表与母版（Full-100 单 Agent 均分仅 39.18）。", size=10.3, color=C_INK, line_spacing=1.20)

    # Always-multi-agent trap card
    add_box(sl, 0.66, 4.58, 5.41, 1.48, fill=C_SOFT_AMBER, border=C_BORDER_AMBER, border_pt=1.0, radius=0.08)
    add_badge(sl, 0.94, 4.84, "2", diameter=0.30, fill=C_AMBER, size=10.5)
    add_text(sl, 1.18, 4.68, 4.72, 0.30, "盲目全用多 Agent 的陷阱：烧算力且反而改坏", size=12.0, color=C_AMBER, bold=True)
    add_text(sl, 0.82, 5.04, 5.10, 0.94, "不仅算力翻倍、耗时拉长，实测经典多 Agent（拆分合并、反复挑刺、同质盲选）极易把原本健康的初稿改崩，Full-100 反而倒退 -1.68 至 -9.90 分。", size=10.3, color=C_INK, line_spacing=1.20)

    # Right column: Demo 2 Solution — Probe-then-Escalate Paradigm
    add_box(sl, 6.52, 1.52, 6.36, 4.70, fill=C_WHITE, border=C_BORDER, border_pt=1.2, radius=0.06)
    add_text(sl, 6.74, 1.64, 5.92, 0.34, "Demo 2 解法：先单后多 · 客观规则分流", size=14.5, color=C_NAVY, bold=True)

    # Step 1: Low-cost probe
    add_box(sl, 6.74, 2.06, 5.92, 1.06, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.0, radius=0.08)
    add_text(sl, 6.90, 2.13, 5.60, 0.26, "Step 1 · 低成本保真试探（单 Agent）", size=11.8, color=C_ROYAL, bold=True)
    add_text(sl, 6.90, 2.42, 5.60, 0.64, "先派 1 个保真优先 Worker A 处理任务产出初稿 Y_A，再由系统执行确定性结构体检 v(Y_A)（F01 有效性 / F02 保真红线 / F04 有效改动）。", size=10.1, color=C_INK, line_spacing=1.18)

    # Step 2a: v = 0 Fast Path
    add_box(sl, 6.74, 3.22, 5.92, 1.02, fill=C_SOFT_GREEN, border=C_BORDER_GREEN, border_pt=1.1, radius=0.08)
    add_text(sl, 6.90, 3.29, 5.60, 0.26, "v(Y_A) = 0（65%–69% 健康任务）→ 单路快路径直出", size=11.8, color=C_GREEN, bold=True)
    add_text(sl, 6.90, 3.58, 5.60, 0.60, "零违背直接交付 Y* = Y_A，省去后续 2 个 Agent 的 31%–34% 算力，并杜绝过度审改导致的健康稿倒退。", size=10.1, color=C_INK, line_spacing=1.18)

    # Step 2b: v >= 1 Escalate
    add_box(sl, 6.74, 4.34, 5.92, 1.02, fill=C_SOFT_AMBER, border=C_BORDER_AMBER, border_pt=1.1, radius=0.08)
    add_text(sl, 6.90, 4.41, 5.60, 0.26, "v(Y_A) >= 1（31%–35% 高危任务）→ 动态扩编 3-Agent 核验", size=11.8, color=C_AMBER, bold=True)
    add_text(sl, 6.90, 4.70, 5.60, 0.60, "触发 Worker B 完整重解 + Deep OOXML 语义差异 + 对称盲评裁判，精准救场（高危子集均值暴涨 +17.04 分）。", size=10.1, color=C_INK, line_spacing=1.18)

    # Bottom navy badge inside right panel
    add_box(sl, 6.74, 5.46, 5.92, 0.62, fill=C_NAVY, border=None, radius=0.12)
    add_text(sl, 6.88, 5.53, 5.64, 0.48, "统一验证载体：OmegaUse-OfficeVal Full-100（n=100）\n单模型锁定 DeepSeek-V4.1-Flash · 规则门控达 44.37 (+5.18 @ 0.69×)", size=10.4, color=C_WHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_bottom_callout(sl, "核心定位", "不是为多 Agent 而堆叠 Agent，而是让系统用可审计的客观规则证明“何时 1 个就够，何时必须 3 个救场”。", 4)

    # =========================================================================
    # Slide 5: 痛点与评测机制 — 真实办公文档为何极难？分数怎么评？
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "痛点与评测：真实办公文档为何极难？分数怎么评？",
        "强耦合 XML 文档易改坏 + 视觉排版与数据约束交织，必须用客观代码断言逐项评测",
    )
    # Left: 2 Core Pain Points (merged OOXML coupling + silent multimodal/data errors)
    add_text(sl, 0.44, 1.48, 5.4, 0.32, "为什么真实办公文档远难于普通对话？", size=14, color=C_NAVY, bold=True)
    pains = [
        (
            "1. OOXML 强耦合 + 隐式保真要求高，极易“改坏原稿”",
            ".docx / .xlsx / .pptx 本质是内部相互引用的 XML 压缩包（样式表、编号、图表锚点、母版、VBA 宏环环相扣）。\n\n用户通常只提“新增/重排”等显式目标，不会明说“别把原 37 条公式写成死数字、别删宏、别毁母版”。普通 Agent 一旦粗暴重写或拆写合并，极易把原本完好的 PPT / Word / Excel 改崩、改乱。",
            C_SOFT_BLUE, C_BORDER, C_ROYAL,
        ),
        (
            "2. 精确公式数据与视觉排版交织，频发“静默出错”",
            "真实办公交付不仅要求代码跑通，还要同时满足精确数据/真公式对象与多模态视觉版式（无文字重叠溢出、图文比例协调、字号行距与模板一致）。\n\n大量缺陷在运行脚本时完全不抛出报错；普通 Agent 既看不到渲染后的页面，又缺乏结构差分自检，交付后才暴露大面积漏项与扣分。",
            C_SOFT_AMBER, C_BORDER_AMBER, C_AMBER,
        ),
    ]
    for i, (h, b, fc, bc, tc) in enumerate(pains):
        y = 1.92 + i * 2.30
        add_box(sl, 0.44, y, 5.45, 2.12, fill=fc, border=bc, border_pt=1.1, radius=0.08)
        add_text(sl, 0.62, y + 0.14, 5.10, 0.34, h, size=12.8, color=tc, bold=True)
        add_text(sl, 0.62, y + 0.54, 5.10, 1.48, b, size=10.8, color=C_INK, line_spacing=1.22)

    # Right: Official Black-Box Grading Mechanism + Real Example (officeval_006)
    add_box(sl, 6.14, 1.48, 6.75, 4.90, fill=C_WHITE, border=C_BORDER, border_pt=1.2, radius=0.06)
    add_text(sl, 6.36, 1.60, 6.30, 0.32, "OmegaUse-OfficeVal 官方两层客观打分机制 (grade_new)", size=14, color=C_NAVY, bold=True)

    # Dim 1 & Dim 2 pills
    add_box(sl, 6.36, 2.02, 3.05, 1.02, fill=C_SOFT_RED, border=C_BORDER_RED, radius=0.08)
    add_text(sl, 6.50, 2.10, 2.78, 0.28, "Dim 1 · 生存门槛 (Windows COM)", size=11.5, color=C_RED, bold=True)
    add_text(sl, 6.50, 2.40, 2.78, 0.58, "真实 Office COM 打开文件；空目录或 XML 损坏直接 0 分！", size=10.2, color=C_INK)

    add_box(sl, 9.56, 2.02, 3.12, 1.02, fill=C_SOFT_BLUE, border=C_BORDER, radius=0.08)
    add_text(sl, 9.70, 2.10, 2.86, 0.28, "Dim 2 · 20–40 条代码断言", size=11.5, color=C_ROYAL, bold=True)
    add_text(sl, 9.70, 2.40, 2.86, 0.58, "每条带权重 (1/3/5分) 与布尔命中；按 实得/满分×100 算分。", size=10.2, color=C_INK)

    # Real example table (officeval_006)
    add_text(sl, 6.36, 3.18, 6.30, 0.28, "真实单题打分样例：officeval_006（共 30 条规则 · 42/60 = 70.0 分）", size=11.5, color=C_DARK, bold=True)
    rows_006 = [
        ("检查规则示例 (dim2_items)", "分值", "结果"),
        ("单选题第 1–10 题题干全部搬入，无缺题", "3", "✓ +3"),
        ("第 10 / 19 题几何示意图随题呈现、未错位", "3", "✓ +3"),
        ("分式以 Word 公式对象真分数排版（非斜杠平排）", "5", "✗ 0"),
        ("选项用制表位分列，全文不含表格对象", "5", "✗ 0"),
        ("页脚沿用模板“第 X 页 共 Y 页”、小五号 9 磅", "3", "✓ +3"),
    ]
    tbl = sl.shapes.add_table(len(rows_006), 3, Inches(6.36), Inches(3.50), Inches(6.32), Inches(2.26)).table
    tbl.columns[0].width = Inches(4.72)
    tbl.columns[1].width = Inches(0.70)
    tbl.columns[2].width = Inches(0.90)
    for r_idx, row in enumerate(rows_006):
        for c_idx, val in enumerate(row):
            cell = tbl.cell(r_idx, c_idx)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r_idx == 0:
                cell.fill.fore_color.rgb = C_NAVY
            else:
                cell.fill.fore_color.rgb = C_WHITE if r_idx % 2 == 1 else C_SOFT_BLUE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c_idx == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = val
            run.font.name = FONT
            run.font.size = Pt(9.8 if r_idx > 0 else 10.2)
            run.font.bold = (r_idx == 0 or c_idx == 2)
            if r_idx == 0:
                run.font.color.rgb = C_WHITE
            elif c_idx == 2 and "✗" in val:
                run.font.color.rgb = C_RED
            elif c_idx == 2 and "✓" in val:
                run.font.color.rgb = C_GREEN
            else:
                run.font.color.rgb = C_INK

    add_text(sl, 6.36, 5.88, 6.32, 0.42, "汇总指标：Equal（100题等权均值） · Labor-W（按人类耗时加权） · Price-W（按外包价值加权）", size=10, color=C_MUTED)
    add_bottom_callout(sl, "严谨前提", "全部 500 次实验（300 次经典基线 + 200 次单/多 Agent 实跑）100% 锁定 deepseek-v4.1-flash，零 rubric 泄漏。", 5)

    # =========================================================================
    # Slide 6: Full-100（300次实跑）实证总览
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "Full-100（300 次实跑）实证：经典多 Agent 反而全部跑输",
        "同模型、同沙箱、同预算上限实测：盲目上经典多 Agent 倒退 -1.68 到 -9.90 分，本方案最高 +5.18 @ 0.69×",
    )
    fit_picture(sl, ASSETS / "chart_full100_leaderboard.png", 0.42, 1.48, 8.35, 4.92, frame=True)

    # Right KPI Cards
    kpis = [
        ("三大经典基线全部负优化", "-1.68 ~ -9.90 分", "Homo-BoN 29.28 (p<0.001)\nPlan-Exec 31.94 (4例损坏)\nActor-Critic 37.51 (烧 1.24× 算力)", C_SOFT_RED, C_BORDER_RED, C_RED),
        ("结构规则门控 [F01|F02]", "42.41 (+3.23)", "仅 31% 任务触发多 Agent\n算力低至 0.66× (13.87M Token)\n大幅击败人类基线 27.79", C_SOFT_BLUE, C_BORDER, C_ROYAL),
        ("C+ 落地门控 [+F04a|F04b]", "44.37 (+5.18)", "仅 35% 触发 · 0.69× 算力\n反超 100% 全量 C-MAV (42.83) +1.54\nUNSEEN80 达 45.69 (+5.69)", C_SOFT_GREEN, C_BORDER_GREEN, C_GREEN),
    ]
    for i, (t, num, body, fc, bc, tc) in enumerate(kpis):
        y = 1.48 + i * 1.66
        add_box(sl, 8.98, y, 3.90, 1.54, fill=fc, border=bc, border_pt=1.2, radius=0.08)
        add_text(sl, 9.16, y + 0.10, 3.56, 0.28, t, size=11.5, color=C_DARK, bold=True)
        add_text(sl, 9.16, y + 0.38, 3.56, 0.38, num, size=18, color=tc, bold=True)
        add_text(sl, 9.16, y + 0.78, 3.56, 0.70, body, size=10.0, color=C_INK, line_spacing=1.18)

    add_bottom_callout(sl, "实证结论", "多 Agent 并非“越多越强”；没有面向强耦合文档的异质策略与客观规则门控，增加 Agent 只会放大协同损耗。", 6)

    # =========================================================================
    # Slide 7: 三大经典多 Agent 范式深度剖析（PPT 核心讲透页）
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "三大经典多 Agent 范式深度剖析：架构、步骤与失败机理",
        "直接对照 baselines.py 真实实现，拆解业内最常见的三类多 Agent 范式为何在办公文档上失效",
    )
    cols = [
        (
            "1", "Plan-and-Execute", "Orchestrator-Workers 拆解合并",
            "Full-100: 31.94 (-7.25) · 1.15× Token",
            [
                ("Step 1 · Planner (1轮)", "调 submit_execution_plan 拆 1–3 个子任务（均 1.43 个）"),
                ("Step 2 · 并行 Workers", "独立沙箱平分预算，各自产出半成品文件"),
                ("Step 3 · Synthesizer", "挂载 /out/_staging 硬拼成最终文档"),
            ],
            "强耦合 XML 不可切碎硬拼：合并极易破坏全局样式/编号/母版，Word 暴跌至 24.32，出现 4 例文件损坏（017/019/046/084）。",
            C_RED,
        ),
        (
            "2", "Actor-Critic", "Reflexion 串行审改循环",
            "Full-100: 37.51 (-1.68) · 1.24× Token",
            [
                ("Step 1 · Actor 写初稿", "在持久沙箱内调 execute_python 产出草稿（≤8轮）"),
                ("Step 2 · Critic 审改", "看结构清单 + 3 张 PNG，调 submit_critique 提修改项"),
                ("Step 3 · 多轮循环", "最多 3 轮（实测均 2.87 轮），无回滚保护"),
            ],
            "过度挑刺诱发破坏性重写：Critic 倾向“为提意见而挑毛病”，迫使 Actor 改坏健康稿，51 负 vs 34 胜且最烧算力（25.92M）。",
            C_AMBER,
        ),
        (
            "3", "Homo-BoN (Best-of-2)", "同质多采样 + 普通视觉裁判",
            "Full-100: 29.28 (-9.90) · 0.96× Token",
            [
                ("Step 1 · 同质双 Worker", "完全相同的中性 Prompt（temp=0.3）并行各跑一半预算"),
                ("Step 2 · 普通渲染", "仅提取文件大小与每份最多 2 张默认预览图"),
                ("Step 3 · Plain Judge", "无 OOXML 结构差异与探针，盲选 Candidate 1 或 2"),
            ],
            "同质盲区 + 裁判失明：两路犯高度相关错误；裁判看不到内部公式/表格/动画，极易把“删掉难题但页面干净”的次品判赢。",
            C_RED,
        ),
    ]
    for i, (num, name, sub, stat, steps_list, why, sc) in enumerate(cols):
        x = 0.44 + i * 4.22
        add_box(sl, x, 1.50, 4.02, 4.92, fill=C_WHITE, border=C_BORDER, border_pt=1.2, radius=0.06)
        # Card top bar
        add_box(sl, x, 1.50, 4.02, 0.72, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.0, radius=0.06)
        add_badge(sl, x + 0.34, 1.86, num, diameter=0.34, fill=C_NAVY)
        add_text(sl, x + 0.58, 1.58, 3.32, 0.30, name, size=14, color=C_NAVY, bold=True)
        add_text(sl, x + 0.58, 1.88, 3.32, 0.26, sub, size=10.0, color=C_MUTED)
        # Stat pill
        add_box(sl, x + 0.16, 2.32, 3.70, 0.34, fill=C_SOFT_RED, border=C_BORDER_RED, radius=0.14)
        add_text(sl, x + 0.20, 2.35, 3.62, 0.28, stat, size=10.5, color=sc, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        # 3 mini step boxes
        for j, (st_t, st_b) in enumerate(steps_list):
            sy = 2.78 + j * 0.80
            add_box(sl, x + 0.16, sy, 3.70, 0.68, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=0.8, radius=0.08)
            add_text(sl, x + 0.28, sy + 0.05, 3.46, 0.24, st_t, size=10.2, color=C_ROYAL, bold=True)
            add_text(sl, x + 0.28, sy + 0.28, 3.46, 0.36, st_b, size=9.4, color=C_INK, line_spacing=1.12)
        # Failure root cause box
        add_box(sl, x + 0.16, 5.20, 3.70, 1.10, fill=C_SOFT_AMBER, border=C_BORDER_AMBER, border_pt=0.9, radius=0.08)
        add_text(sl, x + 0.26, 5.25, 3.50, 0.24, "失败机理：", size=10.0, color=C_AMBER, bold=True)
        add_text(sl, x + 0.26, 5.48, 3.50, 0.78, why, size=9.4, color=C_INK, line_spacing=1.15)

    add_bottom_callout(sl, "设计启示", "办公多 Agent 必须做到三件事：① 不切碎耦合文件；② 构造策略互补的异质完整解；③ 用客观结构证据替代主观挑刺。", 7)

    # =========================================================================
    # Slide 8: Section 02 Divider
    # =========================================================================
    add_divider_slide(prs, tpl, active_idx=2)

    # =========================================================================
    # Slide 9: 总体实现链路 — C-MAV v2.1 异质协同与规则门控（高保真原生可编辑矢量）
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "总体实现链路：C-MAV v2.1 异质协同与规则门控",
        "先由保真优先单 Agent 低成本试探，再由确定性结构规则门控决定快路径放行或动态扩编 3-Agent 核验",
    )
    build_editable_slide09(sl, ASSETS)
    add_bottom_callout(sl, "核心思路", "65%–69% 健康任务 1 个 Agent 低耗直出（省 31%–34% 算力）；31%–35% 告警任务按需展开 3-Agent 精准救场。", 9)

    # =========================================================================
    # Slide 10: 机制拆解（上）— 双契约 (C+, C-) 与异质双策略
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "机制拆解（上）：双契约 (C+, C-) 与异质双策略",
        "透明拆解实际实现：全局固定 Prompt 骨架 + Python 结构预扫描与写后告警闭环，而非“切蛋糕合并”",
    )
    # Left panel: Dual Contract 3-piece implementation
    add_box(sl, 0.44, 1.50, 5.95, 4.92, fill=C_WHITE, border=C_BORDER, border_pt=1.2, radius=0.06)
    add_text(sl, 0.66, 1.62, 5.55, 0.34, "双契约 (C+, C-) 实际怎么做？（不是空口 Prompt）", size=14, color=C_NAVY, bold=True)
    dc_steps = [
        ("1", "动手前 · Python 预扫描 /input", "纯 Python 解压原稿统计公式/图表/VBA/页数/表格清单注入 User Prompt；复杂多图任务加 1 轮只读 Grounding 抄录坐标。"),
        ("2", "思考时 · 全局固定 DUAL_CONTRACT_PROMPT", "100 题共用同一段硬编码规范（零按题定制）：将任务拆成互不重叠的 C+（文件名/内容/版式目标）与 C-（原稿禁破坏项）。"),
        ("3", "写完后 · Python 结构差分自动打回", "每次写完 /out 立刻跑 compute_structural_diff；一旦发现公式归零、图表减少或段落塌缩，告警直接插回下一轮对话逼模型修。"),
    ]
    for i, (b, h, d) in enumerate(dc_steps):
        y = 2.10 + i * 1.38
        add_box(sl, 0.66, y, 5.52, 1.24, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=0.9, radius=0.08)
        add_badge(sl, 0.96, y + 0.32, b, diameter=0.32, fill=C_ROYAL, size=10.5)
        add_text(sl, 1.22, y + 0.14, 4.82, 0.30, h, size=12, color=C_DARK, bold=True)
        add_text(sl, 0.82, y + 0.48, 5.20, 0.72, d, size=10.3, color=C_INK, line_spacing=1.18)

    # Right panel: STRAT_A vs STRAT_B + Contrast with Plan-Execute
    add_box(sl, 6.62, 1.50, 6.26, 4.92, fill=C_WHITE, border=C_BORDER, border_pt=1.2, radius=0.06)
    add_text(sl, 6.84, 1.62, 5.85, 0.34, "异质双策略：不是“各拿一半契约”，而是“互补双完整解”", size=14, color=C_NAVY, bold=True)

    add_box(sl, 6.84, 2.08, 2.82, 2.10, fill=C_SOFT_BLUE, border=C_ROYAL, border_pt=1.2, radius=0.08)
    add_text(sl, 6.98, 2.18, 2.54, 0.30, "Worker A · 保真优先", size=12.5, color=C_ROYAL, bold=True)
    add_text(sl, 6.98, 2.50, 2.54, 1.58, "STRAT_A（最多 8 轮）\n• 遵守完整 C+/C-\n• 优先原文件微创修改\n• 死守公式/宏/母版/样式\n• 独立容器 + PNG 自检", size=10.2, color=C_INK, line_spacing=1.22)

    add_box(sl, 9.84, 2.08, 2.82, 2.10, fill=C_SOFT_AMBER, border=C_AMBER, border_pt=1.2, radius=0.08)
    add_text(sl, 9.98, 2.18, 2.54, 0.30, "Worker B · 完整优先", size=12.5, color=C_AMBER, bold=True)
    add_text(sl, 9.98, 2.50, 2.54, 1.58, "STRAT_B（最多 8 轮）\n• 遵守完整 C+/C-\n• 全力补齐每条 C+ 目标\n• 不惧大改表格/版式\n• 独立容器 + PNG 自检", size=10.2, color=C_INK, line_spacing=1.22)

    # Contrast box vs Plan-Execute
    add_box(sl, 6.84, 4.34, 5.82, 1.92, fill=C_SOFT_GREEN, border=C_BORDER_GREEN, border_pt=1.1, radius=0.08)
    add_text(sl, 7.02, 4.44, 5.48, 0.30, "为何远胜 Plan-and-Execute（31.94 → 42.83 / Oracle 48.61）？", size=12, color=C_GREEN, bold=True)
    add_bullets(sl, 7.02, 4.78, 5.48, 1.40, [
        ("Plan-Execute 串联短板：", "切分半成品再硬拼，任一子任务或合并失败全题崩盘。"),
        ("C-MAV 并联冗余：", "不切任务、不拼文件，A/B 各交 100% 完整成品，互补上限 Oracle 达 48.61 (+9.43, p<0.001)！"),
    ], size=10.3, title_color=C_DARK, spacing=5)

    add_bottom_callout(sl, "关键区别", "双策略负责拉高候选池理论上限（48.61），后续语义差分与对称裁判负责把好方案精准挑出来。", 10)

    # =========================================================================
    # Slide 11: 机制拆解（下）— Deep OOXML 语义差异、对称盲评与防退化微修（高保真原生可编辑矢量）
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "机制拆解（下）：语义差异、对称盲评与防退化微修",
        "深入拆解三大核验机制：Deep OOXML 语义透视、匿名双候选对称盲评与单调防退化微修闭环",
    )
    build_editable_slide11(sl, ASSETS)
    add_text(sl, 12.40, 7.12, 0.58, 0.26, "11", size=10, color=C_MUTED, bold=True, align=PP_ALIGN.RIGHT)

    # =========================================================================
    # Slide 12: 结构规则门控实证 — 65% vs 35% 两极分化与 F04 跃升
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "结构规则门控实证：“65% vs 35%”两极分化与 F04 跃升",
        "规则门控不仅省去 31% 算力，更凭借“拦住健康稿不乱改 + 精准救场告警稿”反超 100% 全量多 Agent",
    )
    fit_picture(sl, ASSETS / "chart_gate_split_and_f04.png", 0.42, 1.48, 8.20, 4.92, frame=True)

    # Right column: Gate rules + F04 hits + Honest note
    add_box(sl, 8.82, 1.48, 4.06, 2.38, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.1, radius=0.08)
    add_text(sl, 8.98, 1.56, 3.74, 0.30, "确定性结构规则门控 v(Y_A)", size=12.5, color=C_NAVY, bold=True)
    add_bullets(sl, 8.98, 1.88, 3.74, 1.90, [
        ("F01 有效性：", "目录非空且 ZIP/XML 可解析"),
        ("F02 保真红线：", "无 VBA 丢失、公式归零、图表减少、段落塌缩"),
        ("F04a 非原样拷贝：", "产物与原稿字节/XML 完全一致 → 触发升级"),
        ("F04b 非请求丢格式：", "单格式输入被无故换掉扩展名 → 触发升级"),
    ], size=9.8, spacing=3)

    add_box(sl, 8.82, 3.98, 4.06, 1.52, fill=C_SOFT_GREEN, border=C_BORDER_GREEN, border_pt=1.1, radius=0.08)
    add_text(sl, 8.98, 4.06, 3.74, 0.28, "F04 新增 4 次命中（全在未见集 · 0 倒退）", size=11.2, color=C_GREEN, bold=True)
    add_text(sl, 8.98, 4.36, 3.74, 1.08, "• F04a: 063 (0→54.35) · 077 (0→64.29)\n  WA 确实把原稿原封不动拷进 /out 交卷\n• F04b: 034 (0→76.74) · 038 (65.38 平)\n• 合并达 44.37 (+5.18) @ 0.69× 算力", size=9.6, color=C_INK, line_spacing=1.18)

    add_box(sl, 8.82, 5.60, 4.06, 0.80, fill=C_SOFT_AMBER, border=C_BORDER_AMBER, border_pt=0.9, radius=0.08)
    add_text(sl, 8.98, 5.66, 3.74, 0.68, "诚实说明：F04 为 100 题冻结回执离线路由重放。F04a 属逻辑必然规则；F04b 需在未来新任务集做前瞻复验。", size=9.0, color=C_AMBER, line_spacing=1.15)

    add_bottom_callout(sl, "帕累托突破", "在 65 题健康稿上强行跑 3-Agent 反跌 -2.36，在 35 题告警稿上升级暴涨 +17.04——这正是先单后多反超全量多 Agent 的根本原因。", 12)

    # =========================================================================
    # Slide 13: 泛化与分维验证 — 未见集更强 + 诚实短板分析
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "泛化与分维度验证：未见集更强 + 诚实短板剖析",
        "零调参未见集 UNSEEN80 (n=80) 增益高于开发集 FIX20，同时坦诚定位两类短板与改进抓手",
    )
    fit_picture(sl, ASSETS / "chart_generalization_breakdown.png", 0.42, 1.48, 8.20, 4.92, frame=True)

    # Right cards
    add_box(sl, 8.82, 1.48, 4.06, 1.56, fill=C_SOFT_GREEN, border=C_BORDER_GREEN, border_pt=1.1, radius=0.08)
    add_text(sl, 8.98, 1.56, 3.74, 0.28, "短任务 (<=1h) 已达理论上限 98%", size=12, color=C_GREEN, bold=True)
    add_text(sl, 8.98, 1.88, 3.74, 1.08, "• 15/16 题判为 v=0 走单 Agent 快路径\n• 均分高达 54.29（Single 仅 40.05，+14.24）\n• 接近人类初级基线 (27.79) 的 2 倍\n• 距 Oracle 上限 (55.28) 仅差 0.99 分", size=9.8, color=C_INK, line_spacing=1.18)

    add_box(sl, 8.82, 3.16, 4.06, 1.72, fill=C_SOFT_AMBER, border=C_BORDER_AMBER, border_pt=1.1, radius=0.08)
    add_text(sl, 8.98, 3.24, 3.74, 0.28, "诚实短板：两类弱势细分领域", size=12, color=C_AMBER, bold=True)
    add_bullets(sl, 8.98, 3.56, 3.74, 1.24, [
        ("Academic Papers (n=14, -3.32)：", "长 Word 细粒度引文与字号色值规范易让视觉裁判误判。"),
        ("Financial Data (n=4, -0.70)：", "需补 LibreOffice 重算后的单元格数值差分探针。"),
    ], size=9.7, spacing=4)

    add_box(sl, 8.82, 5.00, 4.06, 1.40, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.0, radius=0.08)
    add_text(sl, 8.98, 5.08, 3.74, 0.28, "关键辨析：考场内裁判 ≠ 考场外考官", size=11.5, color=C_NAVY, bold=True)
    add_text(sl, 8.98, 5.38, 3.74, 0.96, "以 officeval_032 为例：考场内裁判看不到考官细则，见 WA 页底裁切而判 WB 胜；交卷后考官按精确 9pt/#2F3333 扣分。杜绝偷看答案是科研底线。", size=9.4, color=C_INK, line_spacing=1.18)

    add_bottom_callout(sl, "泛化结论", "UNSEEN80 达 43.25 / 44.07 / 45.69（对比 Single 39.99），在 PPT (+9.23)、多文件 (+9.44)、Excel (+4.43) 全面领跑。", 13)

    # =========================================================================
    # Slide 14: Section 03 Divider
    # =========================================================================
    add_divider_slide(prs, tpl, active_idx=3)

    # =========================================================================
    # Slide 15: Demo 2 交互主线（会议待办）— 原生可编辑（已移除 L0/L2/L3）
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "Demo 2 交互主线（会议待办）：从纪要到按需分波委派",
        "工作项不等于 Agent：先由人核对纪要拆出的待办，再按服务端准入规则决定单主控自办还是分波委派",
    )
    build_editable_slide15(sl)
    add_bottom_callout(sl, "交互主线", "四泳道职责清晰：用户掌确认与停点、主 Agent 管规划汇总、子 Agent 只读分波、服务端规则严守准入与采用门。", 15)

    # =========================================================================
    # Slide 16: Demo 2 工程路径与真实系统运行实景
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "Demo 2 工程路径与真实系统运行实景",
        "后端服务端规则闭环 + Docker 沙箱实时执行，已在 Chrome Dev（1440×1040）完成零报错实机验收",
    )
    # Left: f06_demo2_tech.png + Engineering safeguards box
    fit_picture(sl, FIGURES / "f06_demo2_tech.png", 0.44, 1.50, 6.18, 3.05, frame=True)
    add_box(sl, 0.44, 4.66, 6.18, 1.76, fill=C_SOFT_BLUE, border=C_BORDER, border_pt=1.0, radius=0.08)
    add_text(sl, 0.62, 4.74, 5.82, 0.28, "全栈工程闭环与稳定性加固（已通过 152 项单测 + ruff + tsc）", size=11.5, color=C_NAVY, bold=True)
    add_bullets(sl, 0.62, 5.04, 5.82, 1.32, [
        ("协议零侵入：", "post_risk_gate.py 统一承载 I01–I04 与 F01–F04，TopologyAdmission 保持 extra=\"forbid\"。"),
        ("两层响应式拓扑：", "cmav-visualizer 彻底消除右缘裁切（scrollWidth === clientWidth）。"),
        ("持久化与容错：", "run_state.json 原子落盘与重启自动恢复；localhost/127.0.0.1 CORS 自动配对；安全上限放宽至 60 轮。"),
    ], size=9.5, spacing=3)

    # Right: Real system screenshots stacked (Topology + Delivery)
    fit_picture(sl, BRAIN / "demo2_fixed_topology.png", 6.84, 1.50, 6.04, 2.38, frame=True, border=C_ROYAL)
    add_text(sl, 6.84, 3.90, 6.04, 0.24, "实机截图 ①：两层 C-MAV v2.1 实时拓扑（3-Agent 路径 B 激活，零裁切）", size=9.5, color=C_DARK, bold=True, align=PP_ALIGN.CENTER)

    fit_picture(sl, BRAIN / "demo2_fixed_delivery.png", 6.84, 4.18, 6.04, 2.02, frame=True, border=C_BORDER_GREEN)
    add_text(sl, 6.84, 6.22, 6.04, 0.24, "实机截图 ②：officeval_060 真实 PPT 渲染四图对照（原稿 / WA / WB / 交付 Y*）", size=9.5, color=C_GREEN, bold=True, align=PP_ALIGN.CENTER)

    add_bottom_callout(sl, "真机验收", "本地 Next.js (3000) + FastAPI (8010) + WSL Docker (noble-v2) 全链路跑通，Chrome Dev 控制台 0 报错，支持真实 .pptx 一键下载。", 16)

    # =========================================================================
    # Slide 17: 总结与下一步规划
    # =========================================================================
    sl = add_content_slide(
        prs, tpl,
        "总结与下一步规划：自适应办公协同引擎",
        "以实证推翻“盲目多 Agent”迷思，用客观规则门控与异质核验打通从算法论文到高保真产品的完整闭环",
    )
    summary_cols = [
        (
            "1", "已验证的算法与实证突破", C_ROYAL, C_SOFT_BLUE, C_BORDER,
            [
                ("推翻经典迷思：", "Full-100（300次基线实跑）证明 Plan-Exec / Actor-Critic / Homo-BoN 全部跑输强单 Agent。"),
                ("异质协同 + 规则门控：", "单模型锁死达 42.41 @ 0.66×，加入 F04 后跃升至 44.37 (+5.18) @ 0.69×，反超全量多 Agent。"),
                ("未见集零过拟合：", "UNSEEN80 达 45.69 (+5.69)，短任务 54.29 达理论上限 98%。"),
            ],
        ),
        (
            "2", "已落地的交互与全栈工程闭环", C_GREEN, C_SOFT_GREEN, C_BORDER_GREEN,
            [
                ("双界面统一：", "Demo 2 完整贯通「会议待办」与「真实 Office 文档实战」，共用 post_risk_gate.py 规则内核。"),
                ("实时调度可视化：", "前端两层响应式拓扑 1:1 透视单路快路径与 3-Agent 动态升级全过程。"),
                ("生产级可靠性：", "Docker 沙箱实时渲染、run_state.json 持久化恢复、152 项测试与零报错真机验收通过。"),
            ],
        ),
        (
            "3", "下一阶段 3 项重点攻坚", C_AMBER, C_SOFT_AMBER, C_BORDER_AMBER,
            [
                ("F04 规则正式上线：", "将离线验证零倒退的 F04a/F04b 正式合入线上 post_risk_gate.py 并在新任务集做前瞻验证。"),
                ("攻克两类诚实短板：", "面向学术论文引文规范与财务报表，引入公式重算数值差分与细粒度文本探针，逼近 Oracle 48.61。"),
                ("扩大真实用户盲测：", "依托真机环境推进跨角色用户验收，持续打磨 Agent 调度与人机交接体验。"),
            ],
        ),
    ]
    for i, (num, title, col, fc, bc, items) in enumerate(summary_cols):
        x = 0.44 + i * 4.22
        add_box(sl, x, 1.54, 4.02, 4.84, fill=fc, border=bc, border_pt=1.2, radius=0.08)
        add_badge(sl, x + 0.36, 1.92, num, diameter=0.38, fill=col, size=12)
        add_text(sl, x + 0.64, 1.72, 3.24, 0.40, title, size=14, color=C_NAVY, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_box(sl, x + 0.20, 2.24, 3.62, 0.02, fill=bc, border=None, shape_type=MSO_SHAPE.RECTANGLE)
        add_bullets(sl, x + 0.18, 2.38, 3.66, 3.88, items, size=10.8, title_color=col, spacing=10)

    add_bottom_callout(sl, "致谢", "感谢各位老师与专家的指导！欢迎就 Demo 2 自适应路由算法、Full-100 实证数据与真机系统演示随时提问交流。", 17)

    out_latest = OUTPUT_PPTX.with_name("办公Agent-Demo2自适应执行与C-MAV架构汇报-20261202.pptx")
    prs.save(str(out_latest))
    print(f"SAVED_PPTX_OK: {out_latest} ({len(prs.slides)} slides)")
    try:
        prs.save(str(OUTPUT_PPTX))
        print(f"UPDATED_MAIN_PPTX_OK: {OUTPUT_PPTX}")
    except PermissionError:
        print(f"MAIN_PPTX_LOCKED_SKIPPED: {OUTPUT_PPTX} (open in another app)")


if __name__ == "__main__":
    build_deck()
