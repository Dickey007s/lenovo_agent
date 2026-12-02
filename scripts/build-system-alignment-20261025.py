"""Build a phone-first guide from audited current-system descriptions."""
import hashlib
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/reports/system-alignment-20261025'
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'output/pdf/office-agent-system-guide-20261025.pdf'
CHECKS = ROOT / 'outputs/alignment-20261025/pdf-checks'
DATA = json.loads((REPORT / 'guide.json').read_text(encoding='utf-8'))
W, H, M = 420, 840, 28
CW = W - 2 * M
INK, MUTED, BLUE = '#17242B', '#52616A', '#1759B7'
GREEN, AMBER, LINE = '#13755D', '#975C11', '#DCE3E7'
pdfmetrics.registerFont(TTFont('CN', 'C:/Windows/Fonts/msyh.ttc'))
pdfmetrics.registerFont(TTFont('CNBold', 'C:/Windows/Fonts/msyhbd.ttc'))
SOURCES = [
    ('S1', '产品现状', 'README.md；截至 10 月 25 日新增说明。'),
    ('S2', '架构与接口', 'ARCHITECTURE、API、WORKSPACE_AND_STREAMING 三份当前文档。'),
    ('S3', '同任务接续', 'DR-0087；首轮安排、后续运行与限制。'),
    ('S4', '按证据区分人机分工', 'DR-0088；来源、人的决定与技术缺口。'),
    ('S5', '本次展示的真实运行', 'DR-0092 Evidence；10 月 24 日截图、运行编号与调用数。'),
    ('S6', '自适应机制与实测边界', 'DR-0091 及其 Evidence；18 次运行与受控测试记录。'),
    ('S7', '固定规则的人机交接', 'DR-0071；事项代码及本次三案实际回执。'),
    ('S8', '代码与当前状态记录', '执行方式准入、人机分工、结果检查代码；本次保存的运行状态。'),
    ('S9', '历史五 Agent 示例', 'DR-0090 Evidence；预设分工，不作为自主扩编证据。'),
    ('S10', '本次窄屏只读回看', '10 月 25 日，480 像素浏览器回看原任务；没有提交新运行。'),
]
P = lambda text: escape(text).replace('\n', '<br/>')
styles = {
    'body': ParagraphStyle('body', fontName='CN', fontSize=14.2, leading=22, textColor=HexColor(INK), wordWrap='CJK'),
    'lead': ParagraphStyle('lead', fontName='CN', fontSize=15, leading=23, textColor=HexColor(MUTED), wordWrap='CJK'),
    'title': ParagraphStyle('title', fontName='CNBold', fontSize=23, leading=33, textColor=HexColor(INK), wordWrap='CJK'),
    'small': ParagraphStyle('small', fontName='CN', fontSize=10.4, leading=16, textColor=HexColor(MUTED), wordWrap='CJK'),
    'label': ParagraphStyle('label', fontName='CNBold', fontSize=14.2, leading=21, textColor=HexColor(INK), wordWrap='CJK'),
    'flow': ParagraphStyle('flow', fontName='CN', fontSize=12.5, leading=19, textColor=HexColor(MUTED), wordWrap='CJK'),
}


class Guide:
    def __init__(self):
        OUT.parent.mkdir(parents=True, exist_ok=True)
        CHECKS.mkdir(parents=True, exist_ok=True)
        self.c = canvas.Canvas(str(OUT), pagesize=(W, H), pageCompression=1)
        self.c.setTitle(DATA['title'])
        self.c.setAuthor('Office Agent 项目组 / Codex 整理')
        self.c.setSubject('当前系统逻辑、真实案例、证据与人机交接；手机阅读版')
        self.c.setViewerPreference('DisplayDocTitle', 'true')
        self.y = 0
        self.audit = []
        self.images = {}

    def para(self, text, style='body', x=M, width=CW, after=10, draw=True):
        p = Paragraph(P(text), styles[style])
        _, height = p.wrap(width, H)
        if draw:
            p.drawOn(self.c, x, H-self.y-height)
            self.y += height + after
        return height

    def arrow(self, x, top, length=10):
        self.c.setStrokeColor(HexColor('#8FABB6'))
        self.c.setLineWidth(1)
        self.c.line(x, H-top, x, H-top-length)
        self.c.line(x, H-top-length, x-3, H-top-length+4)
        self.c.line(x, H-top-length, x+3, H-top-length+4)

    def flow(self, items):
        for i, (title, detail) in enumerate(items):
            h1 = self.para(title, 'label', width=CW-48, draw=False)
            h2 = self.para(detail, 'flow', width=CW-48, draw=False)
            height = h1+h2+17
            self.c.setFillColor(HexColor('#F5F8FB'))
            self.c.setStrokeColor(HexColor('#CCD9E4'))
            self.c.roundRect(M, H-self.y-height, CW, height, 4, fill=1, stroke=1)
            self.c.setFillColor(HexColor(BLUE))
            self.c.circle(M+17, H-self.y-20, 9, stroke=0, fill=1)
            self.c.setFillColor(HexColor('#FFFFFF'))
            self.c.setFont('CNBold', 10)
            self.c.drawCentredString(M+17, H-self.y-23.5, str(i+1))
            self.y += 7
            self.para(title, 'label', M+34, CW-48, after=2)
            self.para(detail, 'flow', M+34, CW-48, after=8)
            if i < len(items)-1:
                self.arrow(W/2, self.y+1, 9)
                self.y += 15
        self.y += 10

    def rows(self, items):
        for title, detail in items:
            self.c.setStrokeColor(HexColor(LINE))
            self.c.setLineWidth(.7)
            self.c.line(M, H-self.y, W-M, H-self.y)
            self.y += 9
            self.para(title, 'label', after=3)
            self.para(detail, after=12)

    def note(self, title, text):
        hh = self.para(title, 'label', width=CW-26, draw=False)
        bh = self.para(text, 'body', width=CW-26, draw=False)
        height = hh+bh+22
        self.c.setFillColor(HexColor('#FDF7EC'))
        self.c.rect(M, H-self.y-height, CW, height, stroke=0, fill=1)
        self.c.setFillColor(HexColor(AMBER))
        self.c.rect(M, H-self.y-height, 3, height, stroke=0, fill=1)
        self.y += 9
        self.para(title, 'label', M+13, CW-26, after=3)
        self.para(text, 'body', M+13, CW-26, after=10)
        self.y += 10

    def image(self, block):
        name = block['file']
        file = (ROOT/'outputs/alignment-20261025'/name.split('/', 1)[1]) if name.startswith('phone/') else ROOT/'docs/showcase/office-agent-20261024/images'/name
        with Image.open(file) as im:
            iw, ih = im.size
        sx, sy, sw, sh = block.get('crop', [0, 0, iw, ih])
        if sx < 0 or sy < 0 or sx+sw > iw or sy+sh > ih:
            raise ValueError(f'Invalid screenshot viewport: {name}')
        scale = min(CW/sw, block['height']/sh)
        dw, dh = sw*scale, sh*scale
        x = M + (CW-dw)/2
        bottom = H-self.y-dh
        self.c.saveState()
        clip = self.c.beginPath()
        clip.rect(x, bottom, dw, dh)
        self.c.clipPath(clip, stroke=0, fill=0)
        self.c.drawImage(str(file), x-sx*scale, bottom-(ih-sy-sh)*scale, width=iw*scale, height=ih*scale)
        self.c.restoreState()
        self.c.setStrokeColor(HexColor(LINE))
        self.c.rect(x, bottom, dw, dh, fill=0, stroke=1)
        self.y += dh+7
        self.para(block['caption'], 'small', after=14)
        self.images[name] = {'file': str(file.relative_to(ROOT)), 'sha256': hashlib.sha256(file.read_bytes()).hexdigest(), 'pixels': [iw, ih]}

    def metrics(self, items):
        width = CW/len(items)
        for i, (value, label) in enumerate(items):
            x = M+i*width
            self.c.setFillColor(HexColor(GREEN))
            self.c.setFont('CNBold', 21)
            self.c.drawString(x, H-self.y-25, value)
            self.c.setFillColor(HexColor(MUTED))
            self.c.setFont('CN', 12)
            self.c.drawString(x, H-self.y-47, label)
        self.y += 65

    def swarm(self):
        start = self.y
        self.c.setFillColor(HexColor('#EDF3FC'))
        self.c.roundRect(M, H-start-52, CW, 52, 4, fill=1, stroke=0)
        self.y += 8
        self.para('周度办公简报：一个业务目标', 'label', M+12, CW-24, after=2)
        self.para('初始规划 → 检查可独立处理的工作包', 'flow', M+12, CW-24, after=10)
        self.y = start+72
        top = self.y
        node_h, gap = 72, 12
        colors = [BLUE, GREEN, AMBER]
        names = [('行政分析 Agent', '入职时间表 + 软件权限 PDF'), ('招聘分析 Agent', '文本评测岗位 Word'), ('财务分析 Agent', '2026 往来明细 Excel')]
        self.c.setStrokeColor(HexColor('#A4B3C2'))
        self.c.line(M+10, H-start-52, M+10, H-top-(node_h+gap)*2-node_h/2)
        for i, (title, detail) in enumerate(names):
            yy = top+i*(node_h+gap)
            self.c.line(M+10, H-yy-node_h/2, M+26, H-yy-node_h/2)
            self.c.setFillColor(HexColor('#FFFFFF'))
            self.c.setStrokeColor(HexColor(colors[i]))
            self.c.roundRect(M+26, H-yy-node_h, CW-26, node_h, 4, fill=1, stroke=1)
            self.y = yy+9
            self.para(title, 'label', M+38, CW-50, after=2)
            self.para(detail, 'flow', M+38, CW-50, after=3)
            self.c.setFont('CN', 10)
            self.c.setFillColor(HexColor(colors[i]))
            self.c.drawString(M+38, H-yy-61, '可独立处理 · 只读批准资料')
        self.y = top+3*(node_h+gap)+3
        self.para('机制示意：三项从同一目标分出，不是上下串行依赖。', 'small', after=12)

    def toc(self):
        chapters = {}
        for i, page in enumerate(DATA['pages'], 1):
            chapters.setdefault(page['chapter'], i)
        for chapter, page in chapters.items():
            top = self.y
            self.para(chapter, 'label', width=CW-44, after=8)
            self.c.setFillColor(HexColor(BLUE))
            self.c.setFont('CNBold', 13)
            self.c.drawRightString(W-M, H-top-16, f'{page:02d}')
            self.c.linkRect('', f'page-{page}', (M, H-self.y, W-M, H-top), relative=0, thickness=0)
        self.y += 10

    def sources(self):
        for sid, title, detail in SOURCES:
            self.para(f'{sid}  {title}', 'label', after=1)
            self.para(detail, 'small', after=9)

    def build(self):
        previous = None
        for number, page in enumerate(DATA['pages'], 1):
            self.c.bookmarkPage(f'page-{number}')
            if page['chapter'] != previous:
                self.c.addOutlineEntry(page['chapter'], f'page-{number}', level=0, closed=False)
                previous = page['chapter']
            self.c.addOutlineEntry(page['title'], f'page-{number}', level=1, closed=False)
            self.c.setFillColor(HexColor('#FFFFFF'))
            self.c.rect(0, 0, W, H, stroke=0, fill=1)
            self.c.setFont('CN', 10)
            self.c.setFillColor(HexColor(BLUE))
            self.c.drawString(M, H-29, page['chapter'])
            self.c.setStrokeColor(HexColor(LINE))
            self.c.line(M, H-40, W-M, H-40)
            self.y = 53
            self.para(page['title'], 'title', after=12)
            self.para(page['lead'], 'lead', after=17)
            for block in page['blocks']:
                t = block['type']
                if t == 'p': self.para(block['text'])
                elif t == 'note': self.note(block['title'], block['text'])
                elif t in ('rows', 'terms'): self.rows(block['items'])
                elif t == 'flow': self.flow(block['items'])
                elif t == 'image': self.image(block)
                elif t == 'metrics': self.metrics(block['items'])
                elif t == 'swarm': self.swarm()
                elif t == 'toc': self.toc()
                elif t == 'sources': self.sources()
                else: raise ValueError(t)
            overflow = self.y > H-47
            self.audit.append({'page': number, 'title': page['title'], 'bottom': round(self.y, 2), 'overflow': overflow})
            self.c.setStrokeColor(HexColor(LINE))
            self.c.line(M, 40, W-M, 40)
            self.c.setFont('CN', 8.7)
            self.c.setFillColor(HexColor(MUTED))
            self.c.drawString(M, 24, f'2026.10.25  ·  依据：{page["sources"]}')
            self.c.drawRightString(W-M, 24, f'{number:02d} / {len(DATA["pages"]):02d}')
            self.c.showPage()
        self.c.save()
        (CHECKS/'layout.json').write_text(json.dumps(self.audit, ensure_ascii=False, indent=2), encoding='utf-8')
        bad = [item for item in self.audit if item['overflow']]
        if bad:
            raise RuntimeError(f'Content exceeds page area: {json.dumps(bad, ensure_ascii=False)}')
        reader = PdfReader(OUT)
        extracted = [page.extract_text() or '' for page in reader.pages]
        assert len(extracted) == len(DATA['pages'])
        for i, (page, text) in enumerate(zip(DATA['pages'], extracted), 1):
            assert page['title'].replace(' ', '') in text.replace('\n', '').replace(' ', ''), (i, page['title'])
            assert len(text) > 180, (i, len(text))
            assert '\ufffd' not in text
        doc = pdfium.PdfDocument(str(OUT))
        thumbs = []
        for i in range(len(doc)):
            image = doc[i].render(scale=1.5).to_pil()
            image.save(CHECKS/f'page-{i+1:02d}.png')
            thumb = image.copy()
            thumb.thumbnail((210, 420))
            thumbs.append(thumb)
        for start in range(0, len(thumbs), 12):
            sheet = Image.new('RGB', (210*4, 420*3), '#DCE3E7')
            for i, thumb in enumerate(thumbs[start:start+12]):
                sheet.paste(thumb, ((i%4)*210, (i//4)*420))
            sheet.save(CHECKS/f'contact-{start//12+1}.png')
        result = {'status': 'passed', 'pages': len(reader.pages), 'pageSizePoints': [W, H], 'bodyFontPoints': 14.2,
                  'pageLayoutOverflow': 0, 'textChars': sum(map(len, extracted)), 'pdfBytes': OUT.stat().st_size,
                  'images': self.images, 'sources': SOURCES, 'screenshotsEdited': False,
                  'scope': 'Document production and readonly historical inspection; no new model execution'}
        (REPORT/'validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps({k: result[k] for k in ('status','pages','textChars','pdfBytes','pageLayoutOverflow')}, ensure_ascii=False))
        print(str(OUT))


if __name__ == '__main__':
    Guide().build()
