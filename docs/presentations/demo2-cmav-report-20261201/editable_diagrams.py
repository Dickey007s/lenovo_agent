"""High-fidelity native editable PowerPoint vector diagrams for Slides 9 and 11.

Every box, header, dashed panel, pill, badge, directional arrow/polyline connector,
and 100% of text is a native editable PowerPoint object (Microsoft YaHei).
Only small, text-free transparent-background mini-icons are placed as movable PNG assets.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

FONT = "Microsoft YaHei"
FONT_MONO = "Consolas"

# Harmonized academic publication palette (sampled directly from reference figures)
COL_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
COL_INK = RGBColor(0x1E, 0x29, 0x3B)
COL_MUTED = RGBColor(0x47, 0x55, 0x69)
COL_SLATE = RGBColor(0x2C, 0x3E, 0x56)
COL_SLATE_DARK = RGBColor(0x29, 0x3D, 0x56)
COL_SLATE_BORDER = RGBColor(0x33, 0x41, 0x55)
COL_SLATE_BG = RGBColor(0xE8, 0xEC, 0xF3)
COL_SLATE_LIGHT = RGBColor(0xF2, 0xF7, 0xFD)
COL_ROW_BG = RGBColor(0xE5, 0xED, 0xF8)

COL_BLUE = RGBColor(0x25, 0x63, 0xEB)
COL_BLUE_HDR = RGBColor(0x1E, 0x56, 0xC5)
COL_BLUE_BG = RGBColor(0xEA, 0xF2, 0xFD)
COL_BLUE_PILL = RGBColor(0xDC, 0xEB, 0xFE)
COL_BLUE_PANEL = RGBColor(0xF7, 0xFA, 0xFF)

COL_GREEN = RGBColor(0x15, 0x80, 0x3D)
COL_GREEN_HDR = RGBColor(0x18, 0x7A, 0x45)
COL_GREEN_ARROW = RGBColor(0x16, 0x93, 0x4A)
COL_GREEN_BG = RGBColor(0xE6, 0xF7, 0xEE)
COL_GREEN_CARD = RGBColor(0xDC, 0xF5, 0xE5)
COL_GREEN_PANEL = RGBColor(0xF1, 0xFB, 0xF5)
COL_GREEN_OUT = RGBColor(0xD1, 0xF2, 0xDC)

COL_AMBER = RGBColor(0xC4, 0x6E, 0x12)
COL_AMBER_ARROW = RGBColor(0xD9, 0x77, 0x06)
COL_AMBER_PANEL = RGBColor(0xFE, 0xF7, 0xE8)
COL_AMBER_CARD = RGBColor(0xFD, 0xE8, 0xC8)
COL_AMBER_LIGHT = RGBColor(0xFE, 0xF3, 0xDC)
COL_AMBER_PILL = RGBColor(0xFD, 0xEC, 0xC8)

COL_RED_AMBER = RGBColor(0xC2, 0x41, 0x0C)
COL_FRAME = RGBColor(0xC5, 0xD9, 0xF6)
COL_GRAY_PILL = RGBColor(0xE2, 0xE8, 0xF0)
COL_GRAY_BORDER = RGBColor(0x94, 0xA3, 0xB8)


def _apply_line(shape, color: RGBColor | None, width_pt: float, dash=None) -> None:
    if color is None:
        shape.line.fill.background()
        return
    shape.line.color.rgb = color
    shape.line.width = Pt(width_pt)
    if dash is not None:
        shape.line.dash_style = dash


def _add_arrowhead(shape, *, tail: bool = True, head: bool = False, size: str = "med") -> None:
    ln = shape._element.spPr.get_or_add_ln()
    for tag in ("a:headEnd", "a:tailEnd"):
        existing = ln.find(qn(tag))
        if existing is not None:
            ln.remove(existing)
    if head:
        ln.append(parse_xml(f'<a:headEnd {nsdecls("a")} type="triangle" w="{size}" len="{size}"/>'))
    if tail:
        ln.append(parse_xml(f'<a:tailEnd {nsdecls("a")} type="triangle" w="{size}" len="{size}"/>'))


def add_round_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor | None = COL_WHITE,
    border: RGBColor | None = COL_SLATE_BORDER,
    border_pt: float = 1.5,
    radius: float = 0.08,
    dash=None,
):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    _apply_line(sh, border, border_pt, dash=dash)
    if sh.adjustments:
        sh.adjustments[0] = radius
    sh.shadow.inherit = False
    return sh


def add_label(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    size: float = 10.5,
    color: RGBColor = COL_INK,
    bold: bool = False,
    align=PP_ALIGN.CENTER,
    valign=MSO_ANCHOR.MIDDLE,
    font_name: str = FONT,
    line_spacing: float = 1.12,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0.01)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = font_name
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_pill(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    *,
    fill: RGBColor,
    border: RGBColor | None = None,
    border_pt: float = 1.2,
    text_color: RGBColor = COL_INK,
    size: float = 9.5,
    bold: bool = True,
    radius: float = 0.48,
    icon_path: Path | None = None,
    icon_pad_l: float = 0.08,
    font_name: str = FONT,
):
    sh = add_round_card(slide, x, y, w, h, fill=fill, border=border, border_pt=border_pt, radius=radius)
    if icon_path is not None and icon_path.exists():
        icon_h = h * 0.68
        icon_w = icon_h * 1.15
        place_icon(slide, icon_path, x + icon_pad_l + icon_w / 2, y + h / 2, icon_w, icon_h)
        tx = x + icon_pad_l + icon_w + 0.03
        tw = w - (tx - x) - 0.04
        add_label(slide, tx, y, tw, h, text, size=size, color=text_color, bold=bold, align=PP_ALIGN.LEFT, font_name=font_name)
    else:
        tf = sh.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf.margin_left = tf.margin_right = Inches(0.04)
        tf.margin_top = tf.margin_bottom = Inches(0.01)
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = text
        r.font.name = font_name
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = text_color
    return sh


def place_icon(slide, icon_path: Path, cx: float, cy: float, max_w: float, max_h: float):
    with Image.open(icon_path) as im:
        iw, ih = im.size
    ratio = iw / max(ih, 1)
    if max_w / max(max_h, 1e-6) > ratio:
        h = max_h
        w = h * ratio
    else:
        w = max_w
        h = w / ratio
    return slide.shapes.add_picture(str(icon_path), Inches(cx - w / 2), Inches(cy - h / 2), width=Inches(w), height=Inches(h))


def add_arrow(
    slide,
    pts: list[tuple[float, float]],
    *,
    color: RGBColor = COL_SLATE_BORDER,
    width_pt: float = 2.6,
    arrow_end: bool = True,
    arrow_size: str = "med",
):
    """Add a native PowerPoint vector arrow (straight connector or open freeform polyline)."""
    assert len(pts) >= 2
    if len(pts) == 2:
        (x1, y1), (x2, y2) = pts
        conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        conn.line.color.rgb = color
        conn.line.width = Pt(width_pt)
        conn.shadow.inherit = False
        if arrow_end:
            _add_arrowhead(conn, tail=True, size=arrow_size)
        return conn

    # Multi-segment orthogonal / routed arrow: draw segments with crisp line join + arrowhead on final leg
    # Using individual connected straight connectors guarantees 100% reliable arrowhead rendering in PowerPoint COM
    # (no closed-polygon fill artifact on open freeforms).
    shapes = []
    for idx in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[idx], pts[idx + 1]
        is_last = idx == len(pts) - 2
        conn = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        conn.line.color.rgb = color
        conn.line.width = Pt(width_pt)
        conn.shadow.inherit = False
        ln = conn._element.spPr.get_or_add_ln()
        ln.set("cap", "rnd")
        if is_last and arrow_end:
            _add_arrowhead(conn, tail=True, size=arrow_size)
        shapes.append(conn)
    return shapes[-1]


def add_panel_with_header(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    *,
    hdr_fill: RGBColor,
    body_fill: RGBColor,
    border: RGBColor,
    hdr_h: float = 0.44,
    border_pt: float = 1.6,
    title_size: float = 12.5,
):
    """Draw a rounded card with a crisp colored top header banner."""
    # Main body container
    add_round_card(slide, x, y, w, h, fill=body_fill, border=border, border_pt=border_pt, radius=0.04)
    # Rounded top header + flat bottom overlap strip
    hdr_top = add_round_card(slide, x, y, w, hdr_h, fill=hdr_fill, border=None, radius=0.22)
    flat_h = hdr_h * 0.42
    flat = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y + hdr_h - flat_h), Inches(w), Inches(flat_h))
    flat.fill.solid()
    flat.fill.fore_color.rgb = hdr_fill
    flat.line.fill.background()
    flat.shadow.inherit = False
    # Crisp outer border redraw on top so header corners match body border seamlessly
    add_round_card(slide, x, y, w, h, fill=None, border=border, border_pt=border_pt, radius=0.04)
    # Header title
    add_label(slide, x + 0.08, y + 0.02, w - 0.16, hdr_h - 0.04, title, size=title_size, color=COL_WHITE, bold=True)
    return hdr_top


# =============================================================================
# Slide 9: C-MAV v2.1 + 结构规则门控 (100% Native Editable Vector Diagram)
# =============================================================================
def build_editable_slide09(slide, assets_dir: Path) -> None:
    ic = assets_dir / "icons_s09"

    # Outer frame matching the deck aesthetic
    add_round_card(slide, 0.44, 1.46, 12.45, 4.96, fill=COL_WHITE, border=COL_FRAME, border_pt=1.0, radius=0.02)

    # -------------------------------------------------------------------------
    # Top Row (y = 1.62 .. 3.44, h = 1.82)
    # -------------------------------------------------------------------------
    # Left Input Icons + Labels
    place_icon(slide, ic / "office_docs.png", 1.02, 2.02, 0.78, 0.74)
    add_label(slide, 0.54, 2.40, 0.96, 0.24, "原稿 X", size=10.5, color=COL_INK, bold=True)

    place_icon(slide, ic / "prompt_icon.png", 1.02, 3.00, 0.64, 0.48)
    add_label(slide, 0.50, 3.26, 1.04, 0.24, "编辑指令 I", size=10.5, color=COL_INK, bold=True)

    # Short input arrows into Dual Contract card
    add_arrow(slide, [(1.46, 2.05), (1.84, 2.05)], color=COL_SLATE, width_pt=2.6)
    add_arrow(slide, [(1.46, 3.00), (1.84, 3.00)], color=COL_SLATE, width_pt=2.6)

    # Card 1: 双契约解析
    c1_x, c1_y, c1_w, c1_h = 1.88, 1.62, 1.84, 1.82
    add_round_card(slide, c1_x, c1_y, c1_w, c1_h, fill=COL_BLUE_BG, border=COL_SLATE_BORDER, border_pt=1.5, radius=0.10)
    add_label(slide, c1_x + 0.06, c1_y + 0.08, c1_w - 0.12, 0.28, "双契约解析", size=12.0, color=COL_INK, bold=True)
    add_label(slide, c1_x + 0.06, c1_y + 0.34, c1_w - 0.12, 0.22, "结构预扫描", size=9.8, color=COL_MUTED, bold=True)
    add_pill(
        slide, c1_x + 0.12, c1_y + 0.68, c1_w - 0.24, 0.42, "显式目标 C+",
        fill=COL_GREEN_BG, border=COL_GREEN_ARROW, border_pt=1.3,
        text_color=COL_GREEN, size=9.8, bold=True, icon_path=ic / "target_green.png", icon_pad_l=0.08,
    )
    add_pill(
        slide, c1_x + 0.12, c1_y + 1.22, c1_w - 0.24, 0.42, "隐式保真 C-",
        fill=COL_BLUE_PILL, border=COL_BLUE, border_pt=1.3,
        text_color=COL_SLATE_DARK, size=9.8, bold=True, icon_path=ic / "shield_blue.png", icon_pad_l=0.08,
    )

    # Arrow Card 1 -> Card 2
    add_arrow(slide, [(3.72, 2.53), (4.06, 2.53)], color=COL_BLUE, width_pt=2.8)

    # Card 2: Worker A · 保真优先
    c2_x, c2_y, c2_w, c2_h = 4.10, 1.62, 2.02, 1.82
    add_round_card(slide, c2_x, c2_y, c2_w, c2_h, fill=COL_BLUE_BG, border=COL_BLUE, border_pt=1.7, radius=0.10)
    add_label(slide, c2_x + 0.04, c2_y + 0.08, c2_w - 0.08, 0.26, "Worker A · 保真优先", size=11.4, color=COL_INK, bold=True)
    add_label(slide, c2_x + 0.04, c2_y + 0.34, c2_w - 0.08, 0.22, "原位微创编辑", size=9.8, color=COL_MUTED, bold=True)
    place_icon(slide, ic / "wa_fx_doc.png", c2_x + c2_w / 2, c2_y + 1.18, 1.05, 1.02)

    # Card 3: 结构规则门控
    c3_x, c3_y, c3_w, c3_h = 6.76, 1.62, 1.68, 1.82
    add_round_card(slide, c3_x, c3_y, c3_w, c3_h, fill=COL_SLATE_BG, border=COL_SLATE_BORDER, border_pt=1.7, radius=0.10)
    add_label(slide, c3_x + 0.04, c3_y + 0.08, c3_w - 0.08, 0.28, "结构规则门控", size=11.6, color=COL_INK, bold=True)
    for idx, rule_txt in enumerate(("F01  文件有效", "F02  结构保真", "F04  有效改动")):
        ry = c3_y + 0.44 + idx * 0.43
        add_pill(
            slide, c3_x + 0.14, ry, c3_w - 0.28, 0.34, rule_txt,
            fill=COL_SLATE_DARK, border=None, text_color=COL_WHITE, size=9.2, bold=True,
        )

    # Blue branching arrow from Worker A right -> Gate AND straight down to Deep OOXML
    add_arrow(slide, [(6.12, 2.53), (6.72, 2.53)], color=COL_BLUE, width_pt=2.8)
    add_label(slide, 6.12, 2.02, 0.64, 0.46, "候选稿\nY_A", size=9.6, color=COL_INK, bold=True, line_spacing=1.05)

    # Card 4: 最终交付 Y* = Y_A
    c4_x, c4_y, c4_w, c4_h = 10.90, 1.62, 1.78, 1.82
    add_round_card(slide, c4_x, c4_y, c4_w, c4_h, fill=COL_GREEN_BG, border=COL_GREEN, border_pt=1.8, radius=0.10)
    add_label(slide, c4_x + 0.06, c4_y + 0.07, c4_w - 0.12, 0.24, "最终交付", size=11.6, color=COL_INK, bold=True)
    add_label(slide, c4_x + 0.06, c4_y + 0.30, c4_w - 0.12, 0.24, "Y* = Y_A", size=11.0, color=COL_INK, bold=True)
    place_icon(slide, ic / "delivery_doc.png", c4_x + c4_w / 2, c4_y + 0.96, 0.72, 0.72)
    add_pill(
        slide, c4_x + 0.14, c4_y + 1.40, c4_w - 0.28, 0.30, "省 31%–34% 算力",
        fill=COL_GREEN, border=None, text_color=COL_WHITE, size=8.8, bold=True,
    )

    # Upper Green Fast Path arrow + overlapping pill
    add_arrow(slide, [(8.44, 2.53), (10.86, 2.53)], color=COL_GREEN_ARROW, width_pt=3.2)
    add_label(slide, 8.54, 2.08, 2.24, 0.24, "v(Y_A) = 0 · 65%–69% 任务", size=9.6, color=COL_INK, bold=True)
    add_pill(
        slide, 8.80, 2.36, 1.72, 0.34, "单 Agent 快路径直出",
        fill=COL_GREEN_CARD, border=COL_GREEN_ARROW, border_pt=1.3, text_color=COL_GREEN, size=9.2, bold=True,
    )

    # -------------------------------------------------------------------------
    # Lower Escalation Panel (Dashed Warm Amber Container)
    # -------------------------------------------------------------------------
    ep_x, ep_y, ep_w, ep_h = 1.88, 3.80, 10.80, 1.92
    add_round_card(
        slide, ep_x, ep_y, ep_w, ep_h,
        fill=COL_AMBER_PANEL, border=COL_AMBER, border_pt=1.6, radius=0.06, dash=MSO_LINE_DASH_STYLE.DASH,
    )

    # Downward Amber Arrow from Gate -> Escalation Panel
    add_arrow(slide, [(7.60, 3.44), (7.60, 3.76)], color=COL_AMBER_ARROW, width_pt=3.0)

    # Escalation Panel Header Labels (split cleanly on either side of vertical blue Y_A arrow at x=6.42)
    add_label(
        slide, 2.04, 3.86, 4.24, 0.26, "v(Y_A) ≥ 1 · 31%–35% 高危任务 · 按需扩编",
        size=10.2, color=COL_INK, bold=True, align=PP_ALIGN.LEFT,
    )
    add_label(
        slide, 6.62, 3.86, 2.10, 0.26, "3-Agent 异质核验",
        size=10.2, color=COL_INK, bold=True, align=PP_ALIGN.LEFT,
    )

    # 4 Sub-Cards inside Escalation Panel (y = 4.20 .. 5.62, h = 1.42)
    sy, sh = 4.20, 1.42

    # (a) Worker B · 完整优先
    a_x, a_w = 2.06, 2.30
    add_round_card(slide, a_x, sy, a_w, sh, fill=COL_AMBER_CARD, border=COL_AMBER, border_pt=1.5, radius=0.10)
    add_label(slide, a_x + 0.04, sy + 0.07, a_w - 0.08, 0.24, "(a) Worker B · 完整优先", size=10.6, color=COL_INK, bold=True)
    add_label(slide, a_x + 0.04, sy + 0.30, a_w - 0.08, 0.20, "独立沙箱全面重解", size=9.2, color=COL_MUTED, bold=True)
    place_icon(slide, ic / "wb_rebuild.png", a_x + a_w / 2, sy + 0.94, 1.24, 0.72)

    # (b) Deep OOXML 语义差异
    b_x, b_w = 5.14, 1.98
    add_round_card(slide, b_x, sy, b_w, sh, fill=COL_AMBER_LIGHT, border=COL_SLATE_BORDER, border_pt=1.5, radius=0.10)
    add_label(slide, b_x + 0.04, sy + 0.06, b_w - 0.08, 0.42, "(b) Deep OOXML\n语义差异", size=10.2, color=COL_INK, bold=True, line_spacing=1.06)
    place_icon(slide, ic / "ooxml_diff.png", b_x + b_w / 2, sy + 0.84, 1.32, 0.56)
    add_label(slide, b_x + 0.04, sy + 1.15, b_w - 0.08, 0.22, "XML diff", size=9.4, color=COL_INK, bold=True)

    # (c) 对称盲评视觉裁判
    c_x, c_w = 8.04, 2.12
    add_round_card(slide, c_x, sy, c_w, sh, fill=COL_AMBER_LIGHT, border=COL_SLATE_BORDER, border_pt=1.5, radius=0.10)
    add_label(slide, c_x + 0.04, sy + 0.06, c_w - 0.08, 0.24, "(c) 对称盲评视觉裁判", size=10.4, color=COL_INK, bold=True)
    place_icon(slide, ic / "judge_scale.png", c_x + c_w / 2, sy + 0.45, 0.42, 0.30)
    place_icon(slide, ic / "judge_docs.png", c_x + c_w / 2, sy + 0.90, 1.54, 0.50)
    add_label(slide, c_x + 0.04, sy + 1.16, c_w - 0.08, 0.22, "X / Y_A / Y_B", size=9.6, color=COL_INK, bold=True)

    # (d) 防退化微修门控
    d_x, d_w = 10.52, 1.98
    add_round_card(slide, d_x, sy, d_w, sh, fill=COL_GREEN_CARD, border=COL_GREEN, border_pt=1.5, radius=0.10)
    add_label(slide, d_x + 0.04, sy + 0.07, d_w - 0.08, 0.24, "(d) 防退化微修门控", size=10.4, color=COL_INK, bold=True)
    add_label(slide, d_x + 0.04, sy + 0.31, d_w - 0.08, 0.36, "微创补丁\n+ 回放校验", size=9.2, color=COL_MUTED, bold=True, line_spacing=1.08)
    place_icon(slide, ic / "repair_icons.png", d_x + d_w / 2, sy + 1.02, 1.46, 0.44)

    # Arrows inside Escalation Panel
    # (a) -> (b)
    add_arrow(slide, [(4.36, 4.91), (5.10, 4.91)], color=COL_AMBER_ARROW, width_pt=2.8)
    add_label(slide, 4.38, 4.44, 0.72, 0.44, "候选稿\nY_B", size=9.2, color=COL_INK, bold=True, line_spacing=1.05)

    # (b) -> (c)
    add_arrow(slide, [(7.12, 4.91), (8.00, 4.91)], color=COL_SLATE, width_pt=2.8)
    add_label(slide, 7.12, 4.50, 0.88, 0.38, "差异账本\n+", size=8.8, color=COL_INK, bold=True, line_spacing=0.98)
    add_label(slide, 7.10, 4.96, 0.92, 0.26, "变动页清单", size=8.8, color=COL_INK, bold=True)

    # (c) -> (d)
    add_arrow(slide, [(10.16, 4.91), (10.48, 4.91)], color=COL_SLATE, width_pt=2.8)

    # Vertical Blue Arrow: Y_A branch straight down into (b) Deep OOXML top edge
    add_arrow(slide, [(6.42, 2.53), (6.42, 4.16)], color=COL_BLUE, width_pt=3.0)
    add_label(slide, 6.04, 3.48, 0.38, 0.24, "Y_A", size=9.6, color=COL_INK, bold=True, align=PP_ALIGN.RIGHT)

    # Vertical Green Arrow: (d) top straight up into Card 4 (最终交付) bottom edge
    add_arrow(slide, [(11.78, 4.20), (11.78, 3.48)], color=COL_GREEN_ARROW, width_pt=3.2)

    # Left Orthogonal Routing Arrows:
    # 1. Dual Contract bottom -> Worker B left side
    add_arrow(slide, [(2.80, 3.44), (2.80, 3.64), (1.46, 3.64), (1.46, 5.28), (1.84, 5.28)], color=COL_SLATE, width_pt=2.4)
    # 2. Input bottom -> along bottom margin -> up into Deep OOXML bottom edge ("原稿 X")
    add_arrow(slide, [(0.98, 3.54), (0.98, 5.96), (6.13, 5.96), (6.13, 5.66)], color=COL_SLATE, width_pt=2.4)
    add_label(slide, 5.36, 5.74, 0.74, 0.21, "原稿 X", size=9.0, color=COL_INK, bold=True, align=PP_ALIGN.RIGHT)

    # -------------------------------------------------------------------------
    # Bottom Compact Legend Bar (y = 6.04 .. 6.34)
    # -------------------------------------------------------------------------
    ly = 6.06
    add_pill(slide, 3.24, ly, 1.48, 0.28, "蓝 = 保真优先", fill=COL_BLUE_PILL, border=COL_BLUE, border_pt=1.1, text_color=COL_INK, size=9.0, bold=True)
    add_pill(slide, 4.86, ly, 1.82, 0.28, "绿 = 快路径 / 交付", fill=COL_GREEN_CARD, border=COL_GREEN, border_pt=1.1, text_color=COL_INK, size=9.0, bold=True)
    add_pill(slide, 6.82, ly, 2.26, 0.28, "橙 = 按需升级多 Agent", fill=COL_AMBER_CARD, border=COL_AMBER, border_pt=1.1, text_color=COL_INK, size=9.0, bold=True)
    add_label(slide, 9.20, ly, 3.20, 0.28, "低风险单路直出；高风险按需核验", size=9.6, color=COL_INK, bold=True, align=PP_ALIGN.LEFT)


# =============================================================================
# Slide 11: 三大核验机制拆解 (100% Native Editable Vector Diagram)
# =============================================================================
def build_editable_slide11(slide, assets_dir: Path) -> None:
    ic = assets_dir / "icons_s11"

    py, ph = 1.50, 5.50
    pw = 3.88
    p1_x = 0.44
    p2_x = 4.72
    p3_x = 9.00

    # Connecting horizontal arrows between the 3 panels (drawn first or centered in gaps)
    add_arrow(slide, [(p1_x + pw + 0.04, 4.25), (p2_x - 0.04, 4.25)], color=COL_SLATE_DARK, width_pt=3.6, arrow_size="lg")
    add_arrow(slide, [(p2_x + pw + 0.04, 4.25), (p3_x - 0.04, 4.25)], color=COL_BLUE, width_pt=3.6, arrow_size="lg")

    # =========================================================================
    # Panel 1: ① Deep OOXML 语义差异引擎 (Slate Navy)
    # =========================================================================
    add_panel_with_header(
        slide, p1_x, py, pw, ph, "① Deep OOXML 语义差异引擎",
        hdr_fill=COL_SLATE_DARK, body_fill=COL_SLATE_LIGHT, border=COL_SLATE_DARK,
        hdr_h=0.42, border_pt=1.6, title_size=12.4,
    )

    # Top row: 3 ZIP/XML icons + labels
    doc_labels = ("原稿 X", "候选稿 A", "候选稿 B")
    doc_xs = (p1_x + 0.72, p1_x + pw / 2, p1_x + pw - 0.72)
    for dx, dl in zip(doc_xs, doc_labels):
        place_icon(slide, ic / "zip_xml.png", dx, 2.28, 0.56, 0.56)
        add_label(slide, dx - 0.54, 2.58, 1.08, 0.24, dl, size=9.8, color=COL_INK, bold=True)

    # Converging 3-into-1 arrow -> XML 深度解包器
    add_arrow(slide, [(doc_xs[0], 2.83), (doc_xs[0], 2.93), (doc_xs[2], 2.93), (doc_xs[2], 2.83)], color=COL_SLATE_DARK, width_pt=1.8, arrow_end=False)
    add_arrow(slide, [(doc_xs[1], 2.83), (doc_xs[1], 3.12)], color=COL_SLATE_DARK, width_pt=2.0)

    # Box 1: XML 深度解包器
    add_round_card(slide, p1_x + 0.16, 3.16, pw - 0.32, 0.56, fill=COL_ROW_BG, border=COL_SLATE_DARK, border_pt=1.2, radius=0.14)
    add_label(
        slide, p1_x + 0.22, 3.19, pw - 0.44, 0.50, "XML 深度解包器\n(semantic_diff.py)",
        size=10.4, color=COL_INK, bold=True, line_spacing=1.08,
    )
    add_arrow(slide, [(p1_x + pw / 2, 3.72), (p1_x + pw / 2, 3.94)], color=COL_SLATE_DARK, width_pt=2.0)

    # Box 2: 结构透视账本 (JSON)
    b2_y, b2_h = 3.98, 1.50
    add_round_card(slide, p1_x + 0.16, b2_y, pw - 0.32, b2_h, fill=COL_WHITE, border=COL_SLATE_DARK, border_pt=1.2, radius=0.08)
    add_label(slide, p1_x + 0.22, b2_y + 0.05, pw - 0.44, 0.24, "结构透视账本 (JSON)", size=10.6, color=COL_INK, bold=True)
    ledger_rows = (
        ("excel_mini.png", "Excel <f> 公式 / 图表 <c:f>"),
        ("word_mini.png", "Word 表格与段落增删"),
        ("vba_mini.png", "VBA 宏完整度"),
    )
    for idx, (icon_fn, txt) in enumerate(ledger_rows):
        ry = b2_y + 0.34 + idx * 0.36
        add_pill(
            slide, p1_x + 0.28, ry, pw - 0.56, 0.31, txt,
            fill=COL_ROW_BG, border=None, text_color=COL_INK, size=9.6, bold=True,
            radius=0.18, icon_path=ic / icon_fn, icon_pad_l=0.10,
        )

    # Box 3: 变动页放大镜 (SHA-1)
    b3_y, b3_h = 5.60, 1.26
    add_round_card(slide, p1_x + 0.16, b3_y, pw - 0.32, b3_h, fill=COL_WHITE, border=COL_SLATE_DARK, border_pt=1.2, radius=0.08)
    add_label(slide, p1_x + 0.22, b3_y + 0.04, pw - 0.44, 0.24, "变动页放大镜 (SHA-1)", size=10.4, color=COL_INK, bold=True)
    place_icon(slide, ic / "slides_5strip.png", p1_x + pw / 2, b3_y + 0.54, pw - 0.54, 0.48)
    # Native editable slide numbers 1..5
    strip_left = p1_x + 0.32
    strip_step = (pw - 0.64) / 5.0
    for idx in range(5):
        nx = strip_left + idx * strip_step
        add_label(slide, nx, b3_y + 0.78, strip_step, 0.18, str(idx + 1), size=8.6, color=COL_INK, bold=(idx in (2, 3)))
    # Native editable bottom tags
    add_pill(slide, p1_x + 0.26, b3_y + 0.98, 0.88, 0.22, "未变跳过", fill=COL_GRAY_PILL, border=COL_GRAY_BORDER, border_pt=0.8, text_color=COL_MUTED, size=8.0, bold=True)
    add_pill(slide, p1_x + 1.38, b3_y + 0.98, 1.12, 0.22, "仅渲染变动页", fill=COL_BLUE_PILL, border=COL_BLUE, border_pt=1.1, text_color=COL_BLUE_HDR, size=8.0, bold=True)
    add_pill(slide, p1_x + 2.74, b3_y + 0.98, 0.88, 0.22, "未变跳过", fill=COL_GRAY_PILL, border=COL_GRAY_BORDER, border_pt=0.8, text_color=COL_MUTED, size=8.0, bold=True)

    # =========================================================================
    # Panel 2: ② 对称盲评视觉 + 探针裁判 (Royal Blue)
    # =========================================================================
    add_panel_with_header(
        slide, p2_x, py, pw, ph, "② 对称盲评视觉 + 探针裁判",
        hdr_fill=COL_BLUE_HDR, body_fill=COL_BLUE_PANEL, border=COL_BLUE_HDR,
        hdr_h=0.42, border_pt=1.6, title_size=12.4,
    )

    # Box 1: 只读三目录沙箱
    s1_y, s1_h = 2.04, 1.00
    add_round_card(slide, p2_x + 0.16, s1_y, pw - 0.32, s1_h, fill=COL_WHITE, border=COL_SLATE_DARK, border_pt=1.2, radius=0.08)
    add_label(slide, p2_x + 0.22, s1_y + 0.05, pw - 0.44, 0.24, "只读三目录沙箱", size=10.6, color=COL_INK, bold=True)
    dirs = ("/input", "/cand_a", "/cand_b")
    dw = (pw - 0.64) / 3.0
    for idx, dname in enumerate(dirs):
        dx = p2_x + 0.24 + idx * (dw + 0.08)
        add_pill(
            slide, dx, s1_y + 0.34, dw, 0.30, dname,
            fill=COL_ROW_BG, border=None, text_color=COL_INK, size=8.8, bold=True,
            radius=0.22, icon_path=ic / "folder_mini.png", icon_pad_l=0.06, font_name=FONT_MONO,
        )
    place_icon(slide, ic / "mask_icon.png", p2_x + 1.04, s1_y + 0.81, 0.34, 0.18)
    add_label(slide, p2_x + 1.24, s1_y + 0.70, 2.20, 0.22, "匿名盲评：隐藏来源", size=9.6, color=COL_INK, bold=True, align=PP_ALIGN.LEFT)

    add_arrow(slide, [(p2_x + pw / 2, s1_y + s1_h), (p2_x + pw / 2, 3.24)], color=COL_BLUE, width_pt=2.2)

    # Box 2: 第 1 轮 · 同屏比对 + 探针
    s2_y, s2_h = 3.28, 1.28
    add_round_card(slide, p2_x + 0.16, s2_y, pw - 0.32, s2_h, fill=COL_WHITE, border=COL_SLATE_DARK, border_pt=1.2, radius=0.08)
    add_label(slide, p2_x + 0.22, s2_y + 0.05, pw - 0.44, 0.24, "第 1 轮 · 同屏比对 + 探针", size=10.6, color=COL_INK, bold=True)
    place_icon(slide, ic / "three_pages.png", p2_x + 1.12, s2_y + 0.64, 1.56, 0.64)
    add_label(slide, p2_x + 0.32, s2_y + 0.99, 1.60, 0.22, "原稿 / A / B", size=9.6, color=COL_INK, bold=True)

    place_icon(slide, ic / "ledger_doc.png", p2_x + 2.22, s2_y + 0.58, 0.38, 0.42)
    add_label(slide, p2_x + 1.94, s2_y + 0.86, 0.56, 0.36, "差异\n账本", size=8.4, color=COL_INK, bold=True, line_spacing=1.02)

    add_label(slide, p2_x + 2.48, s2_y + 0.46, 0.24, 0.26, "+", size=13.0, color=COL_INK, bold=True)

    place_icon(slide, ic / "terminal_icon.png", p2_x + 3.16, s2_y + 0.58, 0.48, 0.42)
    add_label(slide, p2_x + 2.66, s2_y + 0.86, 1.02, 0.36, "对称\nPython 探针", size=8.4, color=COL_INK, bold=True, line_spacing=1.02)

    add_arrow(slide, [(p2_x + pw / 2, s2_y + s2_h), (p2_x + pw / 2, 4.76)], color=COL_BLUE, width_pt=2.2)

    # Box 3: 第 2 轮 · 结构化裁决
    s3_y, s3_h = 4.80, 0.86
    add_round_card(slide, p2_x + 0.16, s3_y, pw - 0.32, s3_h, fill=COL_WHITE, border=COL_SLATE_DARK, border_pt=1.2, radius=0.08)
    add_label(slide, p2_x + 0.22, s3_y + 0.05, pw - 0.44, 0.24, "第 2 轮 · 结构化裁决", size=10.6, color=COL_INK, bold=True)
    place_icon(slide, ic / "scale_icon.png", p2_x + 0.62, s3_y + 0.56, 0.52, 0.46)
    add_pill(
        slide, p2_x + 1.00, s3_y + 0.40, 2.54, 0.32, "submit_pairwise_judgment",
        fill=COL_ROW_BG, border=COL_GRAY_BORDER, border_pt=0.8,
        text_color=COL_INK, size=9.0, bold=True, radius=0.22, font_name=FONT_MONO,
    )

    # Bottom Priority Section inside Panel 2
    add_label(slide, p2_x + 0.22, 5.76, pw - 0.44, 0.22, "固定优先级：", size=10.2, color=COL_INK, bold=True)
    add_pill(
        slide, p2_x + 0.18, 6.02, pw - 0.36, 0.36, "文件有效 > 探针/视觉裁判 > 保真告警",
        fill=COL_SLATE_DARK, border=None, text_color=COL_WHITE, size=9.6, bold=True, radius=0.35,
    )
    add_pill(
        slide, p2_x + 0.18, 6.48, pw - 0.36, 0.36, "非平局准确率 63.9% (未见集 64.7%)",
        fill=COL_ROW_BG, border=COL_SLATE_DARK, border_pt=1.1,
        text_color=COL_INK, size=9.3, bold=True, radius=0.35, icon_path=ic / "verify_seal.png", icon_pad_l=0.14,
    )

    # =========================================================================
    # Panel 3: ③ 双边微修 + 单调防退化门控 (Emerald Green)
    # =========================================================================
    add_panel_with_header(
        slide, p3_x, py, pw, ph, "③ 双边微修 + 单调防退化门控",
        hdr_fill=COL_GREEN_HDR, body_fill=COL_GREEN_PANEL, border=COL_GREEN_HDR,
        hdr_h=0.42, border_pt=1.6, title_size=12.4,
    )

    # Top pills: 胜出稿 + 盲审探针清单
    add_pill(slide, p3_x + 0.44, 2.04, 1.08, 0.34, "胜出稿", fill=COL_GREEN_BG, border=COL_GREEN_HDR, border_pt=1.3, text_color=COL_INK, size=10.2, bold=True, radius=0.28)
    add_pill(slide, p3_x + 1.88, 2.04, 1.56, 0.34, "盲审探针清单", fill=COL_GREEN_BG, border=COL_GREEN_HDR, border_pt=1.3, text_color=COL_INK, size=10.2, bold=True, radius=0.28)

    # Converging green arrow -> 双边仲裁器
    add_arrow(slide, [(p3_x + 0.98, 2.38), (p3_x + 0.98, 2.52), (p3_x + 2.66, 2.52), (p3_x + 2.66, 2.38)], color=COL_GREEN_HDR, width_pt=2.0, arrow_end=False)
    add_arrow(slide, [(p3_x + pw / 2, 2.52), (p3_x + pw / 2, 2.68)], color=COL_GREEN_HDR, width_pt=2.2)

    # Box 1: 双边仲裁器
    add_pill(slide, p3_x + 0.18, 2.72, pw - 0.36, 0.36, "双边仲裁器", fill=COL_GREEN_BG, border=COL_GREEN_HDR, border_pt=1.3, text_color=COL_INK, size=10.8, bold=True, radius=0.26)

    # Fork from 双边仲裁器 -> Left (真缺陷) & Right (误报反驳)
    left_cx = p3_x + 1.04
    right_cx = p3_x + pw - 1.04
    add_arrow(slide, [(p3_x + pw / 2, 3.08), (p3_x + pw / 2, 3.20), (left_cx, 3.20), (left_cx, 3.30)], color=COL_GREEN_HDR, width_pt=2.0, arrow_end=False)
    add_arrow(slide, [(p3_x + pw / 2, 3.20), (right_cx, 3.20), (right_cx, 3.30)], color=COL_GREEN_HDR, width_pt=2.0, arrow_end=False)

    add_label(slide, p3_x + 0.16, 3.26, 1.76, 0.42, "真缺陷\n(accepted_ids)", size=9.2, color=COL_INK, bold=True, line_spacing=1.04)
    add_label(slide, p3_x + 1.96, 3.26, 1.76, 0.42, "误报反驳\n(disputed_ids)", size=9.2, color=COL_INK, bold=True, line_spacing=1.04)

    add_arrow(slide, [(left_cx, 3.68), (left_cx, 3.92)], color=COL_GREEN_HDR, width_pt=2.2)
    add_arrow(slide, [(right_cx, 3.68), (right_cx, 3.92)], color=COL_GREEN_HDR, width_pt=2.2)

    # Middle 2 cards: 局部微创补丁 vs 拒绝过度重写
    mc_y, mc_h, mc_w = 3.96, 1.04, 1.66
    add_round_card(slide, p3_x + 0.20, mc_y, mc_w, mc_h, fill=COL_GREEN_BG, border=COL_GREEN_HDR, border_pt=1.2, radius=0.10)
    place_icon(slide, ic / "wrench_icon.png", left_cx, mc_y + 0.38, 0.56, 0.52)
    add_label(slide, p3_x + 0.24, mc_y + 0.72, mc_w - 0.08, 0.24, "局部微创补丁", size=10.0, color=COL_INK, bold=True)

    add_round_card(slide, p3_x + pw - 0.20 - mc_w, mc_y, mc_w, mc_h, fill=COL_GREEN_BG, border=COL_GREEN_HDR, border_pt=1.2, radius=0.10)
    place_icon(slide, ic / "shield_dark.png", right_cx, mc_y + 0.36, 0.46, 0.48)
    add_label(slide, p3_x + pw - 0.18 - mc_w, mc_y + 0.66, mc_w - 0.04, 0.24, "拒绝过度重写", size=10.0, color=COL_INK, bold=True)
    add_pill(
        slide, p3_x + pw - 0.14 - mc_w, mc_y + 0.90, mc_w - 0.12, 0.22, "破解越改越坏",
        fill=COL_GREEN_OUT, border=COL_GREEN_HDR, border_pt=1.0, text_color=COL_GREEN, size=8.0, bold=True,
    )

    # Arrow from 局部微创补丁 -> 单调复测门控
    add_arrow(slide, [(left_cx, mc_y + mc_h), (left_cx, 5.26)], color=COL_GREEN_HDR, width_pt=2.2)

    # Box 2: 单调复测门控 (Replay Gate)
    rg_y, rg_h = 5.30, 0.54
    add_round_card(slide, p3_x + 0.18, rg_y, pw - 0.36, rg_h, fill=COL_GREEN_BG, border=COL_GREEN_HDR, border_pt=1.3, radius=0.16)
    add_label(slide, p3_x + 0.24, rg_y + 0.03, pw - 0.48, rg_h - 0.06, "单调复测门控\n(Replay Gate)", size=10.2, color=COL_INK, bold=True, line_spacing=1.06)

    # Bottom 2-way Replay Decision Fork
    # Left green branch
    add_arrow(slide, [(p3_x + pw / 2 - 0.12, rg_y + rg_h), (p3_x + pw / 2 - 0.12, 6.00), (p3_x + 1.12, 6.00), (p3_x + 1.12, 6.26)], color=COL_GREEN_ARROW, width_pt=2.4)
    add_label(slide, p3_x + 0.14, 5.88, 0.94, 0.38, "通过变多\n且 零回归", size=8.4, color=COL_INK, bold=True, line_spacing=1.02)

    # Right amber/red branch
    add_arrow(slide, [(p3_x + pw / 2 + 0.12, rg_y + rg_h), (p3_x + pw / 2 + 0.12, 6.00), (p3_x + pw - 1.12, 6.00), (p3_x + pw - 1.12, 6.26)], color=COL_RED_AMBER, width_pt=2.4)
    add_label(slide, p3_x + pw - 1.08, 5.88, 0.94, 0.38, "出现回归\n或报错", size=8.4, color=COL_INK, bold=True, line_spacing=1.02)

    # Bottom Outcome Cards
    out_y, out_h = 6.30, 0.56
    # Left: 采纳交付 Y*
    add_round_card(slide, p3_x + 0.18, out_y, 1.54, out_h, fill=COL_GREEN_OUT, border=COL_GREEN_HDR, border_pt=1.3, radius=0.14)
    place_icon(slide, ic / "check_green_circle.png", p3_x + 1.06, out_y + 0.17, 0.24, 0.24)
    place_icon(slide, ic / "check_green_tick.png", p3_x + 0.38, out_y + 0.35, 0.24, 0.26)
    add_label(slide, p3_x + 0.52, out_y + 0.28, 1.16, 0.24, "采纳交付 Y*", size=9.6, color=COL_INK, bold=True)

    # Right: 自动回滚至原胜出稿
    add_round_card(slide, p3_x + 1.84, out_y, 1.86, out_h, fill=COL_AMBER_PILL, border=COL_AMBER, border_pt=1.3, radius=0.14)
    place_icon(slide, ic / "rollback_clock.png", p3_x + 2.77, out_y + 0.17, 0.24, 0.24)
    add_label(slide, p3_x + 1.88, out_y + 0.28, 1.78, 0.24, "自动回滚至原胜出稿", size=9.2, color=COL_INK, bold=True)


# =============================================================================
# Slide 15: Demo 2 用户流程（会议待办 · 100% 原生可编辑，已移除 L0/L2/L3）
# =============================================================================
def _add_flow_node(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str,
    *,
    fill: RGBColor,
    border: RGBColor,
    title_color: RGBColor = COL_INK,
    sub_color: RGBColor = COL_MUTED,
    step_badge: str | None = None,
):
    add_round_card(slide, x, y, w, h, fill=fill, border=border, border_pt=1.2, radius=0.14)
    add_label(slide, x + 0.04, y + 0.06, w - 0.08, 0.24, title, size=9.6, color=title_color, bold=True)
    add_label(slide, x + 0.04, y + 0.30, w - 0.08, 0.22, subtitle, size=7.8, color=sub_color, bold=False)
    if step_badge:
        add_pill(
            slide, x + w - 0.36, y - 0.10, 0.34, 0.19, step_badge,
            fill=COL_SLATE_DARK, border=None, text_color=COL_WHITE, size=7.2, bold=True, radius=0.48,
        )


def _add_rich_lines(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    lines: list[tuple[str, RGBColor, str]],
    *,
    size: float = 8.4,
    line_spacing: float = 1.24,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0.01)
    for idx, (prefix, p_col, body) in enumerate(lines):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.line_spacing = line_spacing
        if prefix:
            r1 = p.add_run()
            r1.text = prefix
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = p_col
        r2 = p.add_run()
        r2.text = body
        r2.font.name = FONT
        r2.font.size = Pt(size)
        r2.font.bold = False
        r2.font.color.rgb = COL_MUTED
    return tb


def build_editable_slide15(slide) -> None:
    """100% native editable 4-swimlane Demo 2 flowchart (all L0/L2/L3 badges removed)."""
    c_orange_hdr = RGBColor(0xE0, 0x6D, 0x22)
    c_orange_bg = RGBColor(0xFF, 0xF5, 0xEC)
    c_orange_bd = RGBColor(0xE8, 0xA8, 0x7C)
    c_navy_hdr = RGBColor(0x1C, 0x45, 0x7A)
    c_blue_hdr = RGBColor(0x21, 0x71, 0xB5)
    c_blue_soft = RGBColor(0xEE, 0xF6, 0xFC)
    c_blue_bd = RGBColor(0x93, 0xC0, 0xE4)
    c_slate_hdr = RGBColor(0x6B, 0x77, 0x85)
    c_slate_card = RGBColor(0xF2, 0xF6, 0xFA)
    c_slate_bd = RGBColor(0xBA, 0xC7, 0xD6)
    c_mint_bg = RGBColor(0xEB, 0xF8, 0xF0)
    c_mint_bd = RGBColor(0x7B, 0xC4, 0x9B)
    c_yellow_bg = RGBColor(0xFE, 0xF8, 0xE1)
    c_yellow_bd = RGBColor(0xD9, 0xA4, 0x26)
    c_lane_bg = RGBColor(0xFA, 0xFB, 0xFD)
    c_lane_bd = RGBColor(0xD8, 0xE2, 0xEE)
    c_arrow_gray = RGBColor(0x8C, 0x99, 0xA8)
    c_red_lbl = RGBColor(0xC5, 0x30, 0x30)

    # Outer white frame
    add_round_card(slide, 0.44, 1.46, 12.45, 4.96, fill=COL_WHITE, border=COL_FRAME, border_pt=1.0, radius=0.02)

    # Top bar inside frame
    add_pill(slide, 0.64, 1.56, 0.56, 0.24, "图 9", fill=c_navy_hdr, border=None, text_color=COL_WHITE, size=8.6, bold=True, radius=0.22)
    add_label(slide, 1.28, 1.54, 4.70, 0.28, "Demo 2 用户流程：从会议纪要到并行交付", size=12.4, color=c_navy_hdr, bold=True, align=PP_ALIGN.LEFT)
    add_label(slide, 6.00, 1.56, 6.60, 0.24, "工作项不等于 Agent：默认主 Agent 自办，有收益才分波委派", size=9.2, color=COL_MUTED, bold=False, align=PP_ALIGN.LEFT)

    # 4 Horizontal Swimlanes
    lanes = [
        (1.88, "用户", "确认 · 判断", c_orange_hdr),
        (2.72, "主 Agent", "拆分 · 规划 · 汇总", c_navy_hdr),
        (3.56, "子 Agent", "只读 · 分波", c_blue_hdr),
        (4.40, "服务端规则", "准入 · 合入", c_slate_hdr),
    ]
    lane_h = 0.78
    for ly, lname, lsub, lcol in lanes:
        add_round_card(slide, 0.64, ly, 1.08, lane_h, fill=lcol, border=None, radius=0.10)
        add_label(slide, 0.66, ly + 0.14, 1.04, 0.24, lname, size=10.2, color=COL_WHITE, bold=True)
        add_label(slide, 0.66, ly + 0.40, 1.04, 0.22, lsub, size=7.8, color=RGBColor(0xEB, 0xF2, 0xFA), bold=False)
        add_round_card(slide, 1.76, ly, 10.92, lane_h, fill=c_lane_bg, border=c_lane_bd, border_pt=0.9, radius=0.04)

    # Step Cards across the 4 Lanes (ZERO L0/L1/L2/L3 badges)
    # Lane 1 (y=1.98, h=0.58)
    _add_flow_node(slide, 1.90, 1.98, 1.24, 0.58, "粘贴会议纪要", "或载入示例", fill=c_orange_bg, border=c_orange_bd, title_color=RGBColor(0x9A, 0x34, 0x12), step_badge="1–2")
    _add_flow_node(slide, 4.62, 1.98, 1.28, 0.58, "逐项核对待办", "可改写 · 点开始", fill=c_orange_bg, border=c_orange_bd, title_color=RGBColor(0x9A, 0x34, 0x12), step_badge="3–4")
    _add_flow_node(slide, 9.72, 1.98, 1.32, 0.58, "人工门", "黄色节点，其余不等", fill=c_yellow_bg, border=c_yellow_bd, title_color=RGBColor(0x92, 0x40, 0x0E))
    _add_flow_node(slide, 11.24, 1.98, 1.30, 0.58, "查看 · 追加", "同一任务继续", fill=c_orange_bg, border=c_orange_bd, title_color=RGBColor(0x9A, 0x34, 0x12))

    # Lane 2 (y=2.82, h=0.58)
    _add_flow_node(slide, 3.28, 2.82, 1.24, 0.58, "拆出待办", "≤ 8 条 · 附纪要原句", fill=c_slate_card, border=c_slate_bd, title_color=c_navy_hdr)
    _add_flow_node(slide, 6.02, 2.82, 1.36, 0.58, "补资料 · 拆工作项", "找出每项要读的文件", fill=c_slate_card, border=c_slate_bd, title_color=c_navy_hdr)
    _add_flow_node(slide, 8.46, 2.82, 1.18, 0.58, "主 Agent 自办", "收益不成立", fill=c_mint_bg, border=c_mint_bd, title_color=COL_GREEN)
    _add_flow_node(slide, 11.24, 2.82, 1.30, 0.58, "汇总交付", "逐项注明出处", fill=c_mint_bg, border=c_mint_bd, title_color=COL_GREEN)

    # Lane 3 (y=3.66, h=0.58)
    _add_flow_node(slide, 8.46, 3.66, 1.18, 0.58, "第 1 波", "独立工作项并行", fill=c_blue_soft, border=c_blue_bd, title_color=c_navy_hdr)
    _add_flow_node(slide, 9.86, 3.66, 1.16, 0.58, "第 2 波", "使用前一波结果", fill=c_blue_soft, border=c_blue_bd, title_color=c_navy_hdr)

    # Lane 4 (y=4.50, h=0.58)
    _add_flow_node(slide, 6.84, 4.50, 1.44, 0.58, "委派判定", "独立分支 · 人工门 · 预算", fill=RGBColor(0xF3, 0xF5, 0xF8), border=c_slate_bd, title_color=COL_SLATE_DARK)
    _add_flow_node(slide, 11.24, 4.50, 1.30, 0.58, "采用门", "来源 · 依赖 · 对账", fill=RGBColor(0xF3, 0xF5, 0xF8), border=c_slate_bd, title_color=COL_SLATE_DARK)

    # Orthogonal Flow Connectors & Pill Annotations
    # 1. 粘贴会议纪要 -> 拆出待办
    add_arrow(slide, [(3.14, 2.27), (3.20, 2.27), (3.20, 3.11), (3.26, 3.11)], color=c_arrow_gray, width_pt=1.5, arrow_size="sm")
    # 2. 拆出待办 -> 逐项核对待办
    add_arrow(slide, [(4.52, 3.11), (4.56, 3.11), (4.56, 2.27), (4.60, 2.27)], color=c_arrow_gray, width_pt=1.5, arrow_size="sm")
    # 3. 逐项核对待办 -> 补资料 · 拆工作项
    add_arrow(slide, [(5.90, 2.27), (5.96, 2.27), (5.96, 3.11), (6.00, 3.11)], color=c_arrow_gray, width_pt=1.5, arrow_size="sm")
    # 4. 补资料 · 拆工作项 -> 委派判定
    add_arrow(slide, [(6.62, 3.40), (6.62, 4.79), (6.82, 4.79)], color=c_arrow_gray, width_pt=1.5, arrow_size="sm")

    # 5. 委派判定 -> 主 Agent 自办 (Green: 收益不成立)
    add_arrow(slide, [(8.28, 4.74), (8.34, 4.74), (8.34, 3.11), (8.44, 3.11)], color=COL_GREEN_ARROW, width_pt=1.8, arrow_size="sm")
    add_pill(slide, 7.52, 3.00, 0.78, 0.22, "收益不成立", fill=COL_WHITE, border=COL_GREEN_ARROW, border_pt=0.9, text_color=COL_GREEN, size=7.2, bold=True)

    # 6. 委派判定 -> 第 1 波 (Blue: 有收益)
    add_arrow(slide, [(8.28, 4.84), (8.40, 4.84), (8.40, 3.95), (8.44, 3.95)], color=c_blue_hdr, width_pt=1.8, arrow_size="sm")
    add_pill(slide, 7.72, 3.84, 0.56, 0.22, "有收益", fill=COL_WHITE, border=c_blue_hdr, border_pt=0.9, text_color=c_blue_hdr, size=7.2, bold=True)

    # 7. 主 Agent 自办 -> 汇总交付
    add_arrow(slide, [(9.64, 3.11), (11.21, 3.11)], color=COL_GREEN_ARROW, width_pt=1.8, arrow_size="sm")

    # 8. 第 1 波 -> 第 2 波
    add_arrow(slide, [(9.64, 3.95), (9.84, 3.95)], color=c_blue_hdr, width_pt=1.8, arrow_size="sm")

    # 9. 第 2 波 -> 人工门 (Amber: 需要判断)
    add_arrow(slide, [(10.38, 3.66), (10.38, 2.59)], color=c_yellow_bd, width_pt=1.8, arrow_size="sm")
    add_pill(slide, 9.68, 2.63, 0.68, 0.21, "需要判断", fill=COL_WHITE, border=c_yellow_bd, border_pt=0.9, text_color=RGBColor(0x92, 0x40, 0x0E), size=7.2, bold=True)

    # 10. 人工门 -> 汇总交付 (Orange: 决定后继续)
    add_arrow(slide, [(10.92, 2.56), (10.92, 2.98), (11.21, 2.98)], color=c_orange_hdr, width_pt=1.6, arrow_size="sm")
    add_pill(slide, 10.48, 2.63, 0.74, 0.21, "决定后继续", fill=COL_WHITE, border=c_orange_hdr, border_pt=0.9, text_color=c_orange_hdr, size=7.0, bold=True)

    # 11. 第 2 波 -> 采用门
    add_arrow(slide, [(11.02, 3.95), (11.12, 3.95), (11.12, 4.79), (11.21, 4.79)], color=COL_SLATE_DARK, width_pt=1.6, arrow_size="sm")

    # 12. 采用门 -> 汇总交付 (Green: 合入)
    add_arrow(slide, [(11.89, 4.50), (11.89, 3.43)], color=COL_GREEN_ARROW, width_pt=1.8, arrow_size="sm")
    add_pill(slide, 11.66, 3.84, 0.46, 0.22, "合入", fill=COL_WHITE, border=COL_GREEN_ARROW, border_pt=0.9, text_color=COL_GREEN, size=7.4, bold=True)

    # 13. 汇总交付 -> 查看 · 追加
    add_arrow(slide, [(11.89, 2.82), (11.89, 2.59)], color=c_navy_hdr, width_pt=1.8, arrow_size="sm")

    # Bottom 3 Native Editable Summary Cards (y = 5.32 .. 6.32, h = 1.00)
    by, bh = 5.32, 1.00
    info_cards = [
        (
            0.64, 3.88, "委派的三种收益",
            [
                ("并行有深度：", COL_INK, "几项工作各自要读不同资料"),
                ("上下文隔离：", COL_INK, "混在一起会互相干扰"),
                ("独立复核：", COL_INK, "需要另一个视角检查"),
            ],
        ),
        (
            4.70, 3.88, "工作流树三种颜色",
            [
                ("绿：", COL_GREEN, "已完成，可继续推进"),
                ("黄：", COL_AMBER, "等人处理，其余分支不等待"),
                ("红：", c_red_lbl, "做不了或被拒绝，转人工"),
            ],
        ),
        (
            8.76, 3.92, "实测（真实模型）",
            [
                ("", COL_INK, "纪要拆 3 项待办：用户 4 步，34 秒全部完成"),
                ("", COL_INK, "6 项工作两波执行（5 + 1 个子 Agent）：约 56 秒"),
                ("", COL_INK, "3 个主题自主分工（1 波 3 个子 Agent）：约 36 秒"),
            ],
        ),
    ]
    for cx, cw, ctitle, clines in info_cards:
        add_round_card(slide, cx, by, cw, bh, fill=c_slate_card, border=c_lane_bd, border_pt=1.0, radius=0.08)
        add_label(slide, cx + 0.12, by + 0.06, cw - 0.24, 0.22, ctitle, size=9.6, color=c_navy_hdr, bold=True, align=PP_ALIGN.LEFT)
        _add_rich_lines(slide, cx + 0.10, by + 0.30, cw - 0.20, bh - 0.34, clines, size=8.2, line_spacing=1.22)
