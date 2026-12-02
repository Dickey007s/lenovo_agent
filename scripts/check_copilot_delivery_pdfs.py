"""Render local PDF deliverables and audit visible text bounds."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "outputs/pdf-export-tools"))
import pymupdf as fitz

out = ROOT / "outputs/copilot-delivery-20261019/pdf-qa"
out.mkdir(parents=True, exist_ok=True)
checks = []
for pdf in sorted((ROOT / "docs/deliverables/copilot-20261019/pdf").glob("*.pdf")):
    document = fitz.open(pdf)
    pages = []
    for index, page in enumerate(document):
        words = page.get_text("words")
        outside = [word[4] for word in words if not page.rect.contains(fitz.Rect(word[:4]))]
        pages.append({"page": index + 1, "characters": len(page.get_text()), "outside": outside})
        page.get_pixmap(matrix=fitz.Matrix(1.2, 1.2)).save(out / f"{pdf.stem}-{index + 1}.png")
    for start in range(0, len(document), 6):
        contact = fitz.open()
        sheet = contact.new_page(width=1000, height=1500)
        for index in range(start, min(start + 6, len(document))):
            column, row = (index - start) % 2, (index - start) // 2
            rect = fitz.Rect(column * 500 + 8, row * 500 + 25, (column + 1) * 500 - 8, (row + 1) * 500 - 8)
            sheet.insert_text((column * 500 + 10, row * 500 + 18), f"{pdf.stem} page {index + 1}", fontsize=10)
            sheet.show_pdf_page(rect, document, index)
        sheet.get_pixmap().save(out / f"{pdf.stem}-contact-{start}.png")
        contact.close()
    checks.append({"file": pdf.name, "pages": pages, "bytes": pdf.stat().st_size})
    document.close()
(out / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(checks, ensure_ascii=False))
