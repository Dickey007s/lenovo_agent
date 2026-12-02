"""Check PDF bounds, navigation, embedded fonts, and readonly capture receipts."""
import json
import sys
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
PDF = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'output/pdf/office-agent-system-guide-20261025.pdf'
OUT = ROOT / 'outputs/alignment-20261025/pdf-checks'
reader = PdfReader(PDF)
outside = []
embedded = set()
links = 0
with pdfplumber.open(PDF) as document:
    for number, page in enumerate(document.pages, 1):
        for char in page.chars:
            if char['x0'] < 0 or char['x1'] > page.width + 0.5 or char['top'] < 0 or char['bottom'] > page.height + 0.5:
                outside.append([number, char['text']])
for page in reader.pages:
    links += len(page.get('/Annots', []))
    for reference in page['/Resources']['/Font'].values():
        font = reference.get_object()
        descriptor = font.get('/FontDescriptor')
        if descriptor and any(key in descriptor.get_object() for key in ('/FontFile', '/FontFile2', '/FontFile3')):
            embedded.add(str(font.get('/BaseFont')))
capture = json.loads((ROOT / 'outputs/alignment-20261025/readonly-capture.json').read_text(encoding='utf-8'))
assert not outside, outside
assert len(embedded) >= 2, embedded
assert links >= 6, links
assert reader.outline
assert not capture['posts'] and not capture['errors'], capture
doc = pdfium.PdfDocument(str(PDF))
for page in (4, 9, 10, 19, 25, 26, 27, 31):
    doc[page - 1].render(scale=390/420).to_pil().save(OUT / f'phone-{page:02d}.png')
result = {'status': 'passed', 'pages': len(reader.pages), 'outOfPageCharacters': outside,
          'embeddedFonts': sorted(embedded), 'internalLinks': links, 'bookmarksPresent': True,
          'capturePosts': len(capture['posts']), 'capturePageErrors': len(capture['errors'])}
(OUT / 'quality.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False))
