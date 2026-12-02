"""Render the frozen holdout audit, without rerunning a provider."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

stem = Path(__file__).resolve().parents[2] / "docs/evidence/DEMO2-PUBLIC-GRAPH-HOLDOUT-20261122"
rows = json.loads(stem.with_suffix(".json").read_text(encoding="utf-8"))["totals"]
canvas = Image.new("RGB", (1120, 520), "white")
d = ImageDraw.Draw(canvas)


def label(x, y, s, size, color="#192e32"):
    font = ImageFont.truetype("msyh.ttc", size)
    d.text((x, y), s, font=font, fill=color, anchor="lm")


label(34, 42, "多派读者，没有多交对一份", 33)
label(36, 89, "两场同组会议 · 四条核对待办 · 同一模型 · 各路线复用同题回执", 19, "#4b5d62")
label(36, 145, "执行路线", 18)
label(292, 145, "严格通过", 18)
label(450, 145, "四条待办的总 tokens", 18)
for i, (k, name) in enumerate([
    ("CC", "原文卡单主控"), ("NN", "两位读者隔离分读"), ("serial", "两位读者串行交接"),
    ("self", "单主控自查并修订"), ("selector", "我们的事前选路"),
    ("difficulty", "按字段数选路"), ("task_router", "模型读题选路"),
]):
    y = 190 + 42 * i
    row = rows[k]
    color = "#177267" if k in ("CC", "selector") else "#6782a0"
    label(36, y, name, 21)
    label(292, y, f'{row["passed"]}/4', 21, "#a44d20" if row["passed"] < 4 else "#294950")
    end = 450 + round(505 * row["tokens"] / 27000)
    d.rectangle((450, y - 7, end, y + 7), fill=color)
    label(end + 12, y, f'{row["tokens"]:,}', 19)
label(36, 490, "串行路线有一份漏了外层结构，答案和出处本身正确。tokens 是成本，不是质量分。", 18, "#4b5d62")
canvas.save(stem.with_suffix(".png"))
