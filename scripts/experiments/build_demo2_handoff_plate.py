"""Build the figure-11 review insert from the unmodified desktop browser capture."""
import argparse
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


def build(image, target, font):
    pdfmetrics.registerFont(TTFont("CJK", str(font)))
    c = Canvas(str(target), pagesize=A4)
    w, h = A4
    c.setTitle("图11增补：两条待办，一项等待人决定")
    def line(x, y, text, size, color="#1A292A"):
        c.setFont("CJK", size)
        c.setFillColor(HexColor(color))
        c.drawString(x, y, text)
    line(36, h-43, "办公 Agent  /  设计方案图 11 增补", 11, "#236B60")
    line(36, h-80, "两条待办，一项等待人决定", 23)
    line(36, h-104, "实拍工作台 · 演示模拟 · 只读分析 · 未执行权限变更", 11)
    shot = ImageReader(str(image))
    iw, ih = shot.getSize()
    scale = min((w-80)/iw, (h-335)/ih)
    sw, sh = iw*scale, ih*scale
    x, y = (w-sw)/2, h-129-sh
    c.drawImage(shot, x, y, width=sw, height=sh)
    c.setStrokeColor(HexColor("#C8D2D3"))
    c.rect(x-3,y-3,sw+6,sh+6)
    line(36, y-32, "01  为什么是 1 / 2？", 13, "#236B60")
    line(36, y-54, "权限申请尚未获批。黄色节点留给负责人，后面的交付节点仍在等待。", 10.5)
    line(36, y-72, "岗位摘录不依赖这项判断，两条待办使用两个独立任务。", 10.5)
    line(36, y-103, "02  绿色勾验证了学历摘录正确吗？", 13, "#236B60")
    line(36, y-125, "没有。原要求是学历，这份模拟稿摘出的是职位名称。", 10.5)
    line(36, y-143, "“分析结束”和“内容可交付”必须分别验收。", 10.5)
    line(36, 28, "2026-11-22   /   桌面及手机走查通过，不是用户研究或多 Agent 收益证明。", 9, "#536365")
    c.showPage()
    c.save()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("image", "target", "font"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    build(args.image, args.target, args.font)
