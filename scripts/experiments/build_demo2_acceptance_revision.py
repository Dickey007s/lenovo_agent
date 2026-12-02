"""Prepare the meeting copy from the issued v1; never write over that document."""
import argparse
import hashlib
import json
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
DELIVERY = ROOT/"docs/设计方案"
EVIDENCE = ROOT/"docs/evidence"


def check_file(file, expected_digest):
    if hashlib.sha256(file.read_bytes()).hexdigest() != expected_digest:
        raise ValueError(f"Unexpected revision of {file.name}")


def build(dest):
    original = DELIVERY/"Demo2委派收益验收增补_评审稿.docx"
    image = EVIDENCE/"DEMO2-SIX-DIMENSIONS-P18-20261122.png"
    check_file(original, "46e7efdc254003a5bfe3f410be5162a006e55bed4601ef45a6ab83d7289a3008")
    check_file(image, "0dc5e416d418fd1320728470d96d878c4e93c91ef00d4a75f3a55222954b987a")
    pilot = json.loads((EVIDENCE/"DEMO2-LEGACY-SCORE-REPLAY-20261122.json").read_bytes())["rounds"][0]
    public = json.loads((EVIDENCE/"DEMO2-PUBLIC-AGENDA-TRANSFER-20261122.json").read_bytes())
    doc = Document(original)
    doc.core_properties.title = "Demo2 委派收益验收增补 v2"
    doc.paragraphs[0].add_run(" v2")
    doc.paragraphs[1].text = "供项目负责人评审。建议保留原分波耗时目标，但不要因快几秒就启用委派。第二页比较首次交付，第三页列出原六维和需要团队决定的验收条件。"
    heading, source, sign_title, sign_fields = doc.paragraphs[-4:]
    if (heading.text, sign_title.text) != ("来源不要混用", "待评审人记录"):
        raise ValueError("Unexpected document structure")
    heading.text = "用旧评分器选稿有没有多交对"
    src = pilot["records"]
    passed = sum(row["routes"]["full_history"] for row in src)
    source.text = (f"六条说明、每条两版材料。不运行评分器，主控合格 {passed}/{len(src)}；"
                   f"运行旧评分器，仍为 {pilot['passed']}/{pilot['n']}。首轮多用 {pilot['calls']} 次调用、"
                   f"{pilot['tokens']:,} tokens。没有一份隔离稿能救回主控错稿，不能据此校准“何时应委派”。")
    sign_title.text = "公开会议的交付差别"
    def total(arm):
        return sum(row[arm]["passed"] for row in public["cases"].values())
    n = len(public["cases"])
    sign_fields.text = (f"另从两场 W3C 会议编制便笺。主控合格 {total('full_history')}/{n}，固定串行 "
                        f"{total('serial')}/{n}，隔离 {total('isolated')}/{n}。在颜色调整议题中，串行稿把提案写成决议；"
                        "隔离稿区分对了，却没给出开场提案的出处。两种错应分别报告。")
    doc.add_page_break()
    doc.add_paragraph("六维是决策输入  不是六种收益", "Title")
    doc.add_paragraph("七月原图把六个任务条件放在左侧，把质量、速度和协调代价放在中间，把候选路线放在右侧。图和讲稿均未给出能逐题复算的权重。")
    # A fixed-height text line would clip Word's inline picture.
    para = doc.add_paragraph()
    para.paragraph_format.line_spacing = 1.0
    para.add_run().add_picture(str(image), width=Cm(16.65))
    cap = doc.add_paragraph()
    cap.paragraph_format.line_spacing = Pt(14)
    cap.add_run("原件：《0716-v2》顺序第 20 张，图上页脚 18/24；《一小时汇报讲稿 v5》P18。").italic = True
    doc.add_heading("六维如何落到一条已确认的待办",1)
    for label,desc in [
        ("价值、截止。","先由业务方说明交给谁、哪类错不可接受。确有截止要求才比较按时且合格的份数。"),
        ("广度、并行。","用批准来源和依赖判断是否能分读。独立工作包从 1 项改判为 2 项，并未让排版便笺多交对一份。"),
        ("风险、预算。","人工权限和写入限制是硬门；模型估算不能放行。分别报告真实调用和 tokens，不用节省秒数抵扣错稿。"),
    ]:
        p = doc.add_paragraph()
        p.add_run(label).bold = True
        p.add_run(desc)
    doc.add_heading("下轮试验前由业务方填写",1)
    p = doc.add_paragraph("本轮不能接受的关键错误：_______________________________________\n在终稿合格的前提下，什么程度的少改或少查才值得委派：________________\n评审决定：□ 采纳本轮试验口径　□ 修改后再议　□ 保留原口径")
    p.paragraph_format.space_after = Pt(0)
    doc.add_paragraph("负责人：________________　日期：________________")
    with dest.open("xb") as file:
        doc.save(file)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_file",type=Path)
    build(p.parse_args().new_file)
