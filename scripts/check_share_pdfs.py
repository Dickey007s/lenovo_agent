import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'outputs/pdf-export-tools'))
import fitz

out = ROOT / 'outputs/pdf-share-checks'
out.mkdir(parents=True, exist_ok=True)
results = []
for pdf in (ROOT / 'output/pdf').glob('*微信阅读版-20261010.pdf'):
    doc = fitz.open(pdf)
    pages = []
    for number, page in enumerate(doc):
        text = page.get_text()
        pages.append({'page': number + 1, 'characters': len(text), 'beginning': text[:110], 'ending': text[-100:]})
        page.get_pixmap(matrix=fitz.Matrix(0.8, 0.8)).save(str(out / f'{pdf.stem}-{number + 1:02}.png'))
    for start in range(0, len(doc), 9):
        contact = fitz.open()
        sheet = contact.new_page(width=900, height=1320)
        for index in range(start, min(start + 9, len(doc))):
            col, row = (index-start) % 3, (index-start) // 3
            rect = fitz.Rect(col*300+5, row*440+22, (col+1)*300-5, (row+1)*440-5)
            sheet.insert_text((col*300+12, row*440+16), f'Page {index + 1}', fontsize=11)
            sheet.show_pdf_page(rect, doc, index)
        sheet.get_pixmap().save(str(out / f'{pdf.stem}-contact-{start + 1:02}.png'))
        contact.close()
    results.append({'file': pdf.name, 'pages': len(doc), 'size': pdf.stat().st_size, 'pageChecks': pages})
    doc.close()
(out / 'checks.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps(results, ensure_ascii=False, indent=2))
