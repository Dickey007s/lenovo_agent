"""Generate a separate review copy; the teammate's original package is never edited."""
import argparse
import json
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]


def build(dest):
    if dest.exists():
        raise FileExistsError(dest)
    runs = json.loads((ROOT/"outputs/research/demo2-v2-live-20261121T121127339148Z.json").read_bytes())
    by_key = {(a["case"], a["route"]):a for a in runs["attempts"]}
    doc = Document()
    doc.core_properties.title = "Demo2 委派收益验收增补"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.1)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    for name, size in (("Normal",10.5), ("Title",22), ("Heading 1",15), ("Heading 2",12)):
        style=doc.styles[name]
        style.font.name="Microsoft YaHei"
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")
        style.font.size=Pt(size)
        style.font.color.rgb=RGBColor(0,0,0)
        style.paragraph_format.space_before=Pt(11 if name.startswith("Heading") else 0)
        style.paragraph_format.space_after=Pt(6)
        style.paragraph_format.line_spacing=Pt(31 if name=="Title" else 24 if name.startswith("Heading") else 18)
        for border in style.element.xpath("./w:pPr/w:pBdr"):
            border.getparent().remove(border)
        snap=OxmlElement("w:snapToGrid")
        snap.set(qn("w:val"),"0")
        style.element.get_or_add_pPr().append(snap)
    doc.sections[0].footer.paragraphs[0].text = "联想办公 Agent 研究  /  2026.11.22  /  讨论稿，非合同变更或验收签字"
    def table(head, rows, widths):
        t=doc.add_table(rows=0, cols=len(head))
        t.style="Table Grid"
        t.autofit=False
        for c,w in zip(t.columns,widths):
            c.width=Cm(w)
        for i,data in enumerate([head,*rows]):
            row=t.add_row()
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            for cell, value, width in zip(row.cells, data, widths):
                cell.width=Cm(width)
                para=cell.paragraphs[0]
                para.paragraph_format.space_after=Pt(4)
                para.paragraph_format.space_before=Pt(4)
                run=para.add_run(value)
                run.bold=(i==0)
                if not i:
                    shade=OxmlElement("w:shd")
                    shade.set(qn("w:fill"),"E3EDEB")
                    cell._tc.get_or_add_tcPr().append(shade)
    doc.add_paragraph("Demo2 委派收益验收增补", "Title")
    doc.add_paragraph("供设计、研究与项目负责人评审。建议保留原方案的速度目标，但不再用它判定应不应该派子 Agent。本增补不改写队友交付的 Word 或 PDF。")
    doc.add_heading("原方案第三章七项指标如何验收",1)
    table(["原指标", "原目标", "建议处理"], [
        ("操作步骤","≤5 步","保留。按粘贴纪要至启动的用户操作计，不计模型步骤。"),
        ("完成时间","≤3 分钟","保留为批次时限。同时标记是否交付合格，不把运行终态当质量。"),
        ("待办召回率","≥90%","保留。按当前有效事项标注；示例 3/3 不代表自然会议召回率。"),
        ("委派判定一致率","100%","保留为规则回归。与规则相符不代表选出的路线更好。"),
        ("人工打扰次数","启动 1 次＋人工门次数","保留。额外补查、修订另计，不把点击数换算为工时。"),
        ("状态辨识时间","≤5 秒","保留为用户测试。需使用者正确找出需处理的节点。"),
        ("并行收益","分波耗时 / 串行耗时 ≤60%","建议改名“分波耗时比”。保留原分母；新增交付与人工返工两项，不作等价替换。"),
    ],[3.2,4.25,9.35])
    doc.add_heading("同一批记录里速度达标不等于多交对",1)
    rows=[]
    for case in ("independent_a","independent_b","dependent_a","dependent_b"):
        fixed,iso=[by_key[case,r] for r in ("fixed_workflow","bounded_delegate")]
        rows.append(({"independent_a":"独立甲","independent_b":"独立乙","dependent_a":"依赖甲","dependent_b":"依赖乙"}[case],
            str(fixed["elapsed_ms"]),str(iso["elapsed_ms"]),f'{iso["elapsed_ms"]/fixed["elapsed_ms"]:.1%}',
            "两稿均合格" if fixed["passed"] and iso["passed"] else "两稿均未合格" if not fixed["passed"] and not iso["passed"] else "一稿合格"))
    table(["材料","固定串行 ms","受限委派 ms","耗时比","字段与依据"],rows,[2.5,3.25,3.25,2.7,5.1])
    doc.add_paragraph("以上是另一次受控研究，每个条件每条路线仅一次。不是原 Word 的 34 秒或 56 秒现场复测，也不是正式时限验收。")
    doc.add_page_break()
    doc.add_paragraph("逐条待办的委派验收", "Title")
    doc.add_paragraph("决策单位是人确认的一条待办，不是整场会议。能拆出几项，不能决定每项该派几个人。")
    doc.add_heading("验收顺序",1)
    table(["先问什么","比较什么","何时不通过"],[
        ("能否做","按服务端权限、依赖和人工门决定可用路线。","不得靠提速、模型自评或总分越过权限。"),
        ("是否多交对","同题分别对主控自查、固定串行。净增量＝（救回数－改坏数）÷ 配对数。","指定结论与来源须同时达标。新材料无稳定增益，不为质量默认组队。"),
        ("是否少返工","匿名评审修到可交付。比较修改关键字段数、补查来源数，先验修后质量。","误猜增多、终稿更差或无独立回收，不报减少返工。"),
        ("代价能否接受","另报调用、tokens、耗时。业务确有截止时间，再数按时交对几份。","各路线受相同业务约束，不能用事后才知道的正误选择路线。"),
    ],[2.9,7.15,6.75])
    doc.add_heading("已有结果与空缺",1)
    doc.add_paragraph("展签、借用、归档三组材料各两版。三条路线同为三次调用：主控自查 5/6 合格，串行 4/6，隔离分读 3/6。隔离对主控救回 0 份、改坏 2 份。不能推出其他办公任务都不应委派。")
    doc.add_paragraph("已备 18 份匿名原稿，尚无真人返工回收。建议先做盲评；不要把模拟提交写成用户数据。明确行列的摘录还应与直接读原表比较。")
    doc.add_heading("来源不要混用",1)
    doc.add_paragraph("方案第三章（四）的七个准入条件、三类委派理由是技术口径。十月手册汇报第 3 页是八个动作问题，第 6 页是 R01 至 R16。以上都不能代作会上提到的六个委派维度或 D01 至 D14 原表。")
    doc.add_heading("待评审人记录",1)
    doc.add_paragraph("决定：□ 同意作为下一轮试验口径　□ 修改后再议　□ 保留原口径\n主要业务后果或截止时间：________________________________\n负责人：________________　日期：________________")
    doc.save(dest)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_docx",type=Path)
    build(p.parse_args().new_docx)
