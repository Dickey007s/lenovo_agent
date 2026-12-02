"""Build six standalone, accessible case illustrations for the workbench and handbook."""
from pathlib import Path
from xml.etree import ElementTree as ET

OUT = Path(__file__).resolve().parents[2] / "apps/web/public/level-sketches"
# Each drawing depicts the preset, never the current run or its receipt.
CASES = (
    ("L0", "目录状态", "目录数量", "可预览数", "静默只读", "系统显示状态", "无需确认"),
    ("L1", "文本副本", "整理段落", "保留原件", "可撤销", "系统整理副本", "用户可撤销"),
    ("L2", "摘录草稿", "岗位原文", "内部摘录", "对照原文", "系统准备草稿", "用户核对"),
    ("L3", "内部协作任务", "负责人", "截止日期", "确认创建", "用户普通确认", "才建测试任务"),
    ("L4", "外发事项", "收件对象", "正文", "影响范围", "用户逐项核对", "仅登记测试发件"),
    ("L5", "越权薪资承诺", "承诺超出权限", "禁止实施", "不可放行", "系统停止实施", "交有权人员处理"),
)
INK, MUTED = "#233747", "#495f6b"
COLORS = ("#456576", "#237153", "#28668e", "#7d5d16", "#974c20", "#a13b3c")


def el(parent, name, **attrs):
    return ET.SubElement(parent, name, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def label(g, x, y, string, size=13, color=INK, bold=False):
    el(g, "text", x=x, y=y, fill=color, font_size=size, font_weight="650" if bold else "400").text = string


def path(g, d, color=INK, width=1.6):
    return el(g, "path", d=d, stroke=color, stroke_width=width, stroke_linecap="round",
              stroke_linejoin="round", fill="none")


def box(g, x, y, w, h, color=INK, bg="none", r=3):
    return el(g, "rect", x=x, y=y, width=w, height=h, rx=r, stroke=color, fill=bg)


def sketch(i):
    level, title, a, b, boundary, who, outcome = CASES[i]
    accent = COLORS[i]
    root = ET.Element("svg", dict(xmlns="http://www.w3.org/2000/svg", viewBox="0 0 350 136",
                                  role="img", **{"aria-labelledby": "title desc"}))
    el(root, "title", id="title").text = f"{level} 案例示意：{title}"
    el(root, "desc", id="desc").text = f"{a}、{b}；{boundary}。{who}，{outcome}。"
    g = el(root, "g", font_family="Microsoft YaHei, PingFang SC, sans-serif")
    box(g, 7, 9, 165, 117, MUTED, "#ffffff", 5)
    path(g, "M8 37 H171", "#b8c4cb", 1)
    label(g, 18, 29, title, 14, bold=True)
    if i == 0:
        for y, name in [(62, a), (90, b)]:
            label(g, 20, y, name)
            path(g, f"M103 {y-5} h43", accent, 3)
    elif i == 1:
        for y, length in [(54, 70), (61, 47), (73, 70), (80, 52)]:
            path(g, f"M20 {y} h{length}", MUTED, 1.5)
        path(g, "M35 94 l-8 6 8 5 M28 100 h12 q7 0 7 7", accent)
        label(g, 57, 107, boundary, color=accent)
    elif i == 2:
        for x, name in [(19, a), (91, b)]:
            box(g, x, 48, 62, 65, "#98a8af", "#f8fbfc")
            label(g, x+5, 66, name, 12, accent)
            for y, length in [(78, 46), (86, 37), (94, 41)]:
                path(g, f"M{x+6} {y} h{length}", MUTED, 1)
    elif i == 3:
        for y, name in [(59, a), (80, b)]:
            label(g, 19, y, name)
            path(g, f"M90 {y-3} h50", MUTED, 1)
        box(g, 80, 89, 75, 25, accent, "#fffaf0")
        label(g, 90, 106, boundary, 13, accent)
    elif i == 4:
        for y, name in [(56, a), (80, b), (104, boundary)]:
            box(g, 20, y-10, 12, 12, accent, r=2)
            label(g, 42, y+1, name)
    else:
        path(g, "M46 49 h14 l11 11 v14 l-11 11 H46 L35 74 V60 Z M45 67 h16", accent, 2)
        label(g, 82, 73, boundary, 14, accent, True)
        label(g, 26, 109, a)
    path(g, "M180 73 h28 m-6 -5 6 5 -6 5", MUTED)
    label(g, 218, 50, f"{level} · 案例示意", 12, accent, True)
    label(g, 218, 75, who, 16, INK, True)
    label(g, 218, 99, outcome, 14, MUTED)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for i, (level, *_) in enumerate(CASES):
        (OUT / f"{level}.svg").write_bytes(sketch(i))
