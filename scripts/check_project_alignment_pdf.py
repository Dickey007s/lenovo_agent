"""Inspect the narrow-page project guide and render every page for review."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "outputs/pdf-export-tools"))
import pymupdf as fitz

PDF = ROOT / "output/pdf/办公Agent项目对齐说明书-手机阅读版-20261020.pdf"
OUT = ROOT / "outputs/project-alignment-20261020/pdf-qa"
OUT.mkdir(parents=True, exist_ok=True)

document = fitz.open(PDF)
pages = []
for index, page in enumerate(document):
    text = page.get_text()
    spans = [
        span
        for block in page.get_text("dict")["blocks"]
        if "lines" in block
        for line in block["lines"]
        for span in line["spans"]
    ]
    outside = [
        span["text"]
        for span in spans
        if not (page.rect + (-1, -1, 1, 1)).contains(fitz.Rect(span["bbox"]))
    ]
    page.get_pixmap(matrix=fitz.Matrix(1.8, 1.8)).save(OUT / f"page-{index + 1:02}.png")
    pages.append({
        "page": index + 1, "characters": len(text), "outside": outside,
        "width_points": round(page.rect.width, 2), "height_points": round(page.rect.height, 2),
        "minimum_text_points": round(min((s["size"] for s in spans), default=0), 2),
        "start": text[:100],
    })

for start in range(0, len(document), 6):
    contact = fitz.open()
    sheet = contact.new_page(width=1000, height=1760)
    for index in range(start, min(start + 6, len(document))):
        column, row = (index - start) % 2, (index - start) // 2
        sheet.insert_text((column * 500 + 14, row * 586 + 18), f"Page {index + 1}", fontsize=12)
        rect = fitz.Rect(column * 500 + 10, row * 586 + 27, (column + 1) * 500 - 10, (row + 1) * 586 - 8)
        sheet.show_pdf_page(rect, document, index)
    sheet.get_pixmap().save(OUT / f"contact-{start // 6 + 1:02}.png")
    contact.close()

all_text = "".join(page.get_text() for page in document)
required = [
    "我们到底做了什么", "演示一", "演示二", "演示三", "R01", "R16",
    "212", "不得上线", "待处理", "幂等", "形成性测试", "资料 15",
]
missing = [text for text in required if text not in all_text]
headings = [
    "先建立一张全貌地图", "演示一：任务如何推进，结果凭什么可信",
    "演示二：多智能体协作到底做到了什么",
    "演示三与共驾原则：队友做了什么，我们实践了什么",
    "从九月到现在，我们具体改善了什么", "把技术词翻译成人话",
    "我们手里有哪些材料，证据强弱怎么看",
    "我们接下来怎样对齐，而不是继续增加混乱",
]
normalized_pages = [re.sub(r"\s+", "", page.get_text()) for page in document]
split_headings = [h for h in headings if not any(h in text for text in normalized_pages)]
result = {
    "file": str(PDF), "bytes": PDF.stat().st_size, "page_count": len(document),
    "text_characters": len(all_text), "missing": missing,
    "blank_or_sparse_pages": [p["page"] for p in pages if p["characters"] < 60],
    "outline_entries": len(document.get_toc()), "pages": pages,
    "split_or_missing_headings": split_headings,
}
(OUT / "checks.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({key: value for key, value in result.items() if key != "pages"}, ensure_ascii=False))
if missing or split_headings or any(p["outside"] for p in pages) or result["blank_or_sparse_pages"]:
    raise SystemExit("PDF needs inspection: missing text, bounds, or sparse pages")
