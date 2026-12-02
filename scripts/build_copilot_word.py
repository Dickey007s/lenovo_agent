"""Create editable Word documents from the existing structured report HTML."""
import base64
import io
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse
from zipfile import ZipFile, ZIP_DEFLATED

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from lxml import html, etree
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "outputs/copilot-word-20261020"
OUT = ROOT / "docs/deliverables/copilot-20261019/word"
OUT.mkdir(parents=True, exist_ok=True)


def clean_heading(text):
    return re.sub(r"[^\w\s\u4e00-\u9fff]", " ", text).strip()


def inline(paragraph, element, bold=False):
    if element.text:
        run = paragraph.add_run(element.text)
        run.bold = bold
    for child in element:
        if child.tag == "br":
            paragraph.add_run().add_break()
        else:
            inline(paragraph, child, bold or child.tag in {"strong", "b"})
        if child.tail:
            run = paragraph.add_run(child.tail)
            run.bold = bold


def image_bytes(src):
    if src.startswith("data:"):
        return base64.b64decode(src.split(",", 1)[1])
    if src.startswith("file:"):
        src = unquote(urlparse(src).path).lstrip("/")
    return Path(src).read_bytes()


def add_image(doc, data, caption):
    im = Image.open(io.BytesIO(data))
    w, h = im.size
    width = min(17, 14.5 * w / h)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = bool(caption)
    shape = p.add_run().add_picture(io.BytesIO(data), width=Cm(width))
    shape._inline.docPr.set("descr", caption or "流程示意图")
    if caption:
        p = doc.add_paragraph(caption, "Caption")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER


def table(doc, el):
    rows = el.xpath(".//tr")
    if not rows:
        return
    cols = max(len(row.xpath("./th|./td")) for row in rows)
    result = doc.add_table(rows=0, cols=cols)
    result.style = "Table Grid"
    result.autofit = False
    fractions = {3: [0.19, 0.405, 0.405], 4: [0.17, 0.39, 0.14, 0.30]}.get(cols, [1 / cols] * cols)
    for col, part in zip(result.columns, fractions):
        col.width = Cm(17 * part)
    for index, row in enumerate(rows):
        cells = result.add_row().cells
        props = result.rows[-1]._tr.get_or_add_trPr()
        props.append(OxmlElement("w:cantSplit"))
        if index == 0:
            props.append(OxmlElement("w:tblHeader"))
        for i, source in enumerate(row.xpath("./th|./td")):
            cells[i].width = Cm(17 * fractions[i])
            p = cells[i].paragraphs[0]
            inline(p, source, index == 0)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.keep_with_next = False
            for run in p.runs:
                run.font.size = Pt(9.5)
            if index == 0:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "E9EEF3")
                cells[i]._tc.get_or_add_tcPr().append(shade)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def blocks(doc, parent):
    for el in parent:
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.lower()
        if el.get("data-word-image"):
            add_image(doc, image_bytes(el.get("data-word-image")), "流程与状态关系")
        elif tag == "img":
            add_image(doc, image_bytes(el.get("src")), el.get("alt", ""))
        elif tag == "figure" and el.xpath(".//img"):
            img = el.xpath(".//img")[0]
            add_image(doc, image_bytes(img.get("src")), img.get("alt", ""))
        elif tag == "table":
            table(doc, el)
        elif tag in {"p", "blockquote", "pre"}:
            if el.xpath(".//img"):
                for img in el.xpath(".//img"):
                    add_image(doc, image_bytes(img.get("src")), img.get("alt", ""))
            elif el.text_content().strip():
                p = doc.add_paragraph()
                inline(p, el)
        elif tag in {"ul", "ol"}:
            for item in el.xpath("./li"):
                p = doc.add_paragraph(style="List Bullet" if tag == "ul" else "List Number")
                inline(p, item)
        elif tag in {"h2", "h3", "h4"}:
            doc.add_heading(clean_heading(el.text_content()), level=2)
        elif tag not in {"script", "style", "svg", "button"}:
            blocks(doc, el)


def create(item):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(1.9)
    section.left_margin = section.right_margin = Cm(2)
    for style_name in ["Normal", "Title", "Subtitle", "Heading 1", "Heading 2", "Caption", "List Bullet", "List Number"]:
        style = doc.styles[style_name]
        style.font.name = "Microsoft YaHei"
        style.font.color.rgb = RGBColor(0, 0, 0)
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal = doc.styles["Normal"]
    normal.font.size = Pt(10.5)
    normal.paragraph_format.line_spacing = 1.2
    normal.paragraph_format.space_after = Pt(7)
    for name, size in [("Title", 21), ("Heading 1", 14), ("Heading 2", 11.5), ("Caption", 9)]:
        doc.styles[name].font.size = Pt(size)
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(14)
    doc.styles["Heading 1"].paragraph_format.space_after = Pt(7)
    doc.add_paragraph(clean_heading(item["title"]), "Title")
    doc.add_paragraph("2026 年 10 月 20 日", "Subtitle")
    blocks(doc, html.fragment_fromstring(item["intro"], create_parent="div"))
    for panel in item["panels"]:
        doc.add_heading(clean_heading(panel["heading"]), level=1)
        blocks(doc, html.fragment_fromstring(panel["body"], create_parent="div"))
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    doc.core_properties.title = item["title"]
    doc.core_properties.author = "Office Agent 项目组"
    doc.core_properties.subject = "系统设计与人机共驾原则实践"
    target = OUT / item["name"].replace(".html", ".docx")
    doc.save(target)
    with ZipFile(target) as archive:
        for name in archive.namelist():
            if name.endswith(".xml"):
                etree.fromstring(archive.read(name))
        xml = etree.fromstring(archive.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        text = "".join(xml.xpath("//w:t/text()", namespaces=ns))
        for panel in item["panels"]:
            assert clean_heading(panel["heading"]) in text
        assert len(text) > 500
    return {"file": target.name, "bytes": target.stat().st_size, "text_characters": len(text),
            "tables": len(doc.tables), "images": len(doc.inline_shapes)}


items = json.loads((SOURCE / "documents.json").read_text(encoding="utf-8"))
checks = [create(item) for item in items]
zip_path = OUT.parent / "办公Agent设计文档_Word版_20261020.zip"
with ZipFile(zip_path, "w", ZIP_DEFLATED) as archive:
    for item, check in zip(items, checks):
        archive.write(OUT / check["file"], f'{check["file"][:2]}-{clean_heading(item["title"])}.docx')
(SOURCE / "structural-checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"documents": checks, "zip": str(zip_path)}, ensure_ascii=False))
