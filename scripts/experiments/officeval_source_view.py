"""Sandbox-only, bounded source lookup. No benchmark annotations or expected outputs."""
from functools import lru_cache
from pathlib import Path
import subprocess
import time

ROOT=Path("/input")

def entries(p):
    ext=p.suffix.lower()
    if ext==".pptx":
        from pptx import Presentation
        for i,s in enumerate(Presentation(p).slides,1):
            chunks=[x.text for x in s.shapes if x.has_text_frame]
            yield f"slide {i}; id {s.slide_id}"," | ".join(chunks)
            if s.has_notes_slide and s.notes_slide.notes_text_frame:
                yield f"slide {i}; notes",s.notes_slide.notes_text_frame.text
    elif ext in (".xlsx",".xlsm"):
        from openpyxl import load_workbook
        wb=load_workbook(p,read_only=True,data_only=True)
        try:
            for ws in wb.worksheets[:100]:
                for i,row in enumerate(ws.iter_rows(max_row=min(ws.max_row or 1,250),max_col=min(ws.max_column or 1,48)),1):
                    yield f"{ws.title}!row {i}"," | ".join(f"{c.column_letter}:{str(c.value)[:180]}" for c in row if c.value is not None)
        finally:
            wb.close()
    elif ext==".docx":
        from docx import Document
        d=Document(p)
        for i,v in enumerate(d.paragraphs,1):
            yield f"paragraph {i}",v.text
        for j,t in enumerate(d.tables,1):
            for i,row in enumerate(t.rows,1):
                yield f"table {j}; row {i}"," | ".join(c.text[:180] for c in row.cells)
    elif ext==".pdf":
        proc=subprocess.run(["pdftotext","-f","1","-l","80","-layout",str(p),"-"],capture_output=True,timeout=15,check=True)
        for i,page in enumerate(proc.stdout.decode(errors="replace").split("\f"),1):
            for j,line in enumerate(page.splitlines(),1):
                yield f"page {i}; line {j}",line
    else:
        yield "file metadata only",f"{p.name}; {p.stat().st_size} bytes"

@lru_cache(maxsize=32)
def _index(name):
    p=ROOT/name
    result=[]
    try:
        for loc,txt in entries(p):
            if txt.strip():
                result.append((loc,txt[:1200]))
            if len(result)>=12000:
                break
    except Exception as exc:
        result.append(("read error",type(exc).__name__))
    return result

def lookup(terms=(),file=None,limit=12):
    """Return locators and text. Rank by literal term matches; empty terms show first entries."""
    if isinstance(terms,str): terms=[terms]
    words=[str(t).casefold() for t in terms if t][:12]
    out=[]
    for p in sorted(ROOT.iterdir()):
        if not p.is_file() or (file and str(file).casefold() not in p.name.casefold()): continue
        for loc,txt in _index(p.name):
            s=(loc+" "+txt).casefold()
            n=sum(t in s for t in words)
            if n or not words:
                out.append((-n,p.name,loc,txt))
    out.sort(key=lambda x:x[0])
    return [dict(file=f,location=l,value=t[:350]) for _,f,l,t in out[:max(1,min(int(limit),30))]]
