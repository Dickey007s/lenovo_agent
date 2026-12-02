"""Render the four-page offline meeting brief; leave issued PDFs untouched."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[2]
DES = ROOT / "docs/设计方案"
EV = ROOT / "docs/evidence"
PAPERS = ROOT / "docs/research/delegation-figures"
W, H = 960, 540
INK, MUTED, BLUE, GREEN, RED = "#192B30", "#455D63", "#185779", "#166550", "#9C422D"


def build(dest, font_dir):
    for key, name in [("body", "Deng.ttf"), ("head", "Dengb.ttf")]:
        pdfmetrics.registerFont(TTFont(key, str(font_dir / name)))
    with (EV / "DEMO2-DELIVERY-TRANSITIONS-20261121.csv").open(encoding="utf-8-sig") as f:
        pairs = [row for row in csv.DictReader(f) if row["batch"] == "equal_calls"]
    counts = {}
    for base in ("full_history", "serial"):
        rows = [r for r in pairs if r["baseline"] == base]
        assert len({(r["case"], r["variant"]) for r in rows}) == len(rows) == 6
        counts[base] = Counter(r["isolated_transition"] for r in rows)
        assert counts[base].keys() <= {"both_pass", "both_fail", "rescued", "spoiled"}
    full, serial = counts.values()
    nums = [full["both_pass"] + full["spoiled"], serial["both_pass"] + serial["spoiled"],
            full["both_pass"] + full["rescued"]]
    assert nums == [5, 4, 3] and (full["rescued"], full["spoiled"]) == (0, 2)
    notices = json.loads((EV / "demo3-same-notice-20261122/observations.json").read_bytes())
    assert [(r["after"]["revision"], r["after"]["receipt"]) for r in notices["rows"]] == [(1, False), (2, False)]
    if dest.exists():
        raise FileExistsError(dest)
    c = Canvas(str(dest), pagesize=(W, H), pageCompression=1, invariant=1)
    c.setTitle("办公 Agent 阶段评审：三项原型与委派取舍")
    c.setAuthor("办公 Agent 项目组 · 会议讨论稿")

    def text(x, y, value, size=17, *, bold=False, color=INK, width=None):
        face = "head" if bold else "body"
        if pdfmetrics.stringWidth(value, face, size) > (width or W - x - 32):
            raise ValueError(f"Text overflows at {x}, {y}: {value}")
        c.setFont(face, size)
        c.setFillColor(HexColor(color))
        c.drawString(x, H-y, value)

    def line(x, y, end):
        c.setStrokeColor(HexColor("#BCCACE")); c.line(x, H-y, end, H-y)

    def pic(file, x, y, w, h):
        c.drawImage(str(file), x, H-y-h, w, h, preserveAspectRatio=True, anchor="c", mask="auto")

    def page(num, label, title, caption):
        c.bookmarkPage(f"p{num}"); c.addOutlineEntry(label, f"p{num}")
        text(40, 31, "办公 Agent   /   设计阶段评审", 12, bold=True, color=BLUE)
        text(726, 31, "2026.11.22   /   讨论稿", 12, color=MUTED)
        line(40, 43, 920)
        text(40, 92, title, 31, bold=True)
        text(40, 125, caption, 17, color=MUTED)
        line(40, 505, 920)
        text(40, 525, label, 11, color=MUTED)
        text(878, 525, f"{num} / 4", 12, color=MUTED)

    page(1, "原型取舍", "三个原型，各自回答一个办公决定",
         "建议重点打磨 Demo 3 与 Demo 1；Demo 2 保留待办确认，自动组队继续论证。")
    columns = [
        ("01", "Demo 3：这一步谁能决定？", "p_b6_lens.png", "原方案图 15 · 风险判定",
         ["外部测试通知改了正文，旧核对失效。", "即使登记测试发件，也未真实送达。"], "保留：分级与权责边界"),
        ("02", "Demo 1：该停在哪条证据？", "p_b3_review.png", "原方案图 6 · 原文核对",
         ["两段话说法不同，先核对适用对象。", "选原文位置，不等于决定业务口径。"], "上下文收束、证据链放大并定位"),
        ("03", "Demo 2：要办哪几件事？", "p_b5_tree.png", "原方案图 11 · 待办流程",
         ["从纪要抽出交付物，由人逐项确认。", "同批有三项待办，不代表要派三个人。"], "保留：确认与按项查看流程"),
    ]
    for i,(n,title,img,cap,lines,keep) in enumerate(columns):
        x = 40 + i*298
        text(x, 172, n, 16, bold=True, color=GREEN)
        text(x, 203, title, 19, bold=True, width=280)
        pic(DES / "figures" / img, x, 220, 278, 153)
        text(x, 389, cap, 11, color=MUTED)
        for j,v in enumerate(lines): text(x, 420+23*j, v, 14, width=280)
        text(x, 479, keep, 16, bold=True, color=BLUE, width=280)
    c.showPage()

    page(2, "研究方法", "同一条已确认的待办，才有可比的三条路线",
         "先守住只读、来源和人工确认边界。再比较：谁多交对一份，谁给核对者少留一道难题？")
    pics = [
        ("MasRouter", "masrouter.png", "先选协作方式，再分角色和模型。", "Yue 等，ACL 2025，图 1", "757"),
        ("AgentDropout", "agentdropout.png", "在不同轮次移除冗余成员和通信。", "Wang 等，ACL 2025，图 1", "1170"),
    ]
    for i,(name,file,desc,credit,id_) in enumerate(pics):
        x = 40+i*448
        text(x, 169, name, 20, bold=True, color=BLUE)
        text(x, 195, desc, 16)
        pic(PAPERS / file, x, 209, 420, 131)
        text(x, 358, credit+" · 原图区裁切、缩放", 11, color=MUTED)
        c.linkURL(f"https://aclanthology.org/2025.acl-long.{id_}/",(x,H-363,x+300,H-342),relative=0)
    line(40, 377, 920)
    text(40, 409, "本项目如何验证", 18, bold=True, color=GREEN)
    text(196, 409, "同一份材料，分别让单主控自查、两位读者串行核查、两位读者隔离分读。", 16)
    text(196, 439, "每份稿同时核对结论和依据。只赢一次作答、却不赢同预算串行，不能归功于委派。", 15)
    text(40, 484, "两张论文图按 CC BY 4.0 引用。可点击图注查看原文。论文结果不是本产品的试验成绩。", 12, color=MUTED)
    c.linkURL("https://creativecommons.org/licenses/by/4.0/",(40,H-488,205,H-470),relative=0)
    c.showPage()

    page(3, "配对实验", "这批六条待办里，委派没有多交对一份",
         "同一模型，每题每条路线三次调用。三组材料各有两个变体，不代表六场独立会议。")
    text(40, 177, "首次交付合格：值和依据都对", 20, bold=True)
    for i,(label,n) in enumerate(zip(["单主控自查","固定串行分读","隔离分读汇总"],nums)):
        y=229+i*64
        text(40,y,label,18)
        for j in range(6):
            c.setFillColor(HexColor((GREEN if i==0 else BLUE) if j<n else "#E0E7E8"))
            c.rect(176+43*j,H-y-2,38,20,fill=1,stroke=0)
        text(451,y,f"{n} / 6",20,bold=True)
    text(556, 177, "逐题比较，比平均秒数更有用", 20, bold=True)
    text(556, 226, f"救回 {full['rescued']} 份，改坏 {full['spoiled']} 份", 27, bold=True, color=RED)
    text(556, 260, "相对单主控，净变化为 -2/6。", 17)
    text(556, 297, "借用日期原本可以确定为周五，隔离稿却请人重查。", 14)
    text(556, 323, "另一份归档稿结论正确，但没有附够依据。", 14)
    line(40, 389, 920)
    text(40, 429, "怎样量化", 18, bold=True, color=GREEN)
    text(154, 429, "首次交付净增益 =（救回的错稿份数 减去 改坏的好稿份数）÷ 同题份数。", 16)
    text(40, 475, "另一项已定位原文的办公摘要重复五次，主控首稿和委派均为 5/5。没有业务截止时，不因快一两秒给委派加分。", 14, color=MUTED)
    c.showPage()

    page(4, "验收决定", "会后先验证人是否少返工，再谈自动派工",
         "以下是建议，不是已获批准的终选或承诺。请在原有验收台账里记决定与理由。")
    rows=[
        ("01", "原型清单", "建议保留三个办公原型，以 Demo 3 为主。",
         "个人出行是否另做，或书面同意调整范围；论文与专利仍是预期成果。"),
        ("02", "质量门槛", "先说清哪类错不能接受，再在新材料上同题比较。",
         "例如把仍在讨论的提案写成已决定。是否值回成本，不能看完输赢再定。"),
        ("03", "真人返工", "让核查办公资料的人实际修稿，记录改了几处、补查了几份来源。",
         "先看修后是否合格，再比工作量。18 份匿名稿已备好；尚无已核实的真人结果。"),
        ("04", "交付边界", "队友的 Word、十八图和 PDF 保留。图 11 折叠 v2 已在本地桌面、手机验证。",
         "云端旧图的折叠仍会切换样例。Teams 未测，只报告我方结果。"),
    ]
    for i,(n,k,action,limit) in enumerate(rows):
        y=179+i*76
        text(40,y,n,16,bold=True,color=GREEN)
        text(84,y,k,19,bold=True)
        text(215,y,action,17,bold=True)
        text(215,y+28,limit,15,color=MUTED)
        if i<3: line(40,y+45,920)
    text(40, 478, "现场先定一件事：对哪一类真实待办，多交对什么或少查什么，才值得再请一个 AI 来读？", 17, bold=True, color=BLUE)
    c.showPage(); c.save()


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_pdf",type=Path)
    p.add_argument("--fonts",type=Path,default=Path("C:/Windows/Fonts"))
    a=p.parse_args(); build(a.new_pdf,a.fonts)
