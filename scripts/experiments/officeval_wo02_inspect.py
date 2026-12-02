"""Bounded read-only OfficeVal observation, for Linux containers with /input mounted."""

import json
import math
from pathlib import Path
import re
import resource
import signal
import subprocess
import time
from zipfile import ZipFile

from lxml import etree
from PIL import Image


ROOT = Path("/input")
MAX_JSON = 12000
MAX_XML = 8 << 20


def brief(value, limit=150):
    return " ".join(str(value).split())[:limit]


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def xml(z, name):
    info = z.getinfo(name)
    if info.file_size > MAX_XML:
        raise ValueError("large XML")
    data = z.read(info)
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False,
                             huge_tree=False)
    root = etree.fromstring(data, parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError("doctype")
    return root


def nodes(root, tag):
    return root.iter("{*}" + tag)


def words(root):
    return brief(" ".join((node.text or "")[:150] for _, node in zip(range(24), nodes(root, "t"))))


def office(path):
    with ZipFile(path) as z:
        if len(z.infolist()) > 4500:
            raise ValueError("large archive")
        ext = path.suffix.lower()
        if ext == ".docx":
            root = xml(z, "word/document.xml")
            ps = [s for p in nodes(root, "p") if (s := words(p))]
            tables = []
            for _, tbl in zip(range(4), nodes(root, "tbl")):
                rows = tbl.findall("{*}tr")
                cells = rows[0].findall("{*}tc") if rows else []
                tables.append({"rows": len(rows), "first_row_cells": len(cells),
                               "sample": [words(c) for c in cells[:5]]})
            return {"paragraphs": ps[:8], "tables": tables}
        if ext == ".pptx":
            from pptx import Presentation
            # Use presentation order, not part numbering; package loader reads all
            # parts so cap aggregate uncompressed bytes before opening it.
            if sum(i.file_size for i in z.infolist()) > 72 << 20:
                raise ValueError("large presentation")
            deck = Presentation(path)
            slides = []
            for i, slide in enumerate(deck.slides):
                if i == 6:
                    break
                note = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
                slides.append({"page": i + 1, "text": words(slide._element),
                               "notes": brief(note.text) if note is not None else ""})
            return {"slide_count": len(deck.slides), "slides": slides}
        book = xml(z, "xl/workbook.xml")
        relationships = xml(z, "xl/_rels/workbook.xml.rels")
        rels = {r.get("Id"): r.get("Target", "") for r in relationships
                if r.get("TargetMode") != "External"}
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = [words(si) for _, si in zip(range(5000), nodes(xml(z, "xl/sharedStrings.xml"), "si"))]
        sheets = []
        for _, s in zip(range(8), nodes(book, "sheet")):
            rid = next((v for k, v in s.attrib.items() if k.endswith("}id")), "")
            target = rels.get(rid, "")
            part = target.lstrip("/") if target.startswith("/") else "xl/" + target
            if not re.fullmatch(r"xl/worksheets/[A-Za-z0-9_.-]+\.xml", part):
                continue
            ws = xml(z, part)
            dim = next(nodes(ws, "dimension"), None)
            extent = dim.get("ref") if dim is not None else None
            if extent is None:
                last_row = last_col = 0
                for cell in nodes(ws, "c"):
                    match = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})", cell.get("r", ""))
                    if match:
                        col = 0
                        for ch in match[1]:
                            col = col * 26 + ord(ch) - 64
                        last_row = max(last_row, int(match[2]))
                        last_col = max(last_col, col)
                extent = {"last_row": last_row, "last_col": last_col}
            samples = []
            for _, row in zip(range(3), nodes(ws, "row")):
                values = []
                for _, cell in zip(range(7), nodes(row, "c")):
                    val = cell.findtext("{*}v", "")
                    if cell.get("t") == "s":
                        val = shared[int(val)] if val.isdecimal() and len(val) < 7 and int(val) < len(shared) else ""
                    elif cell.get("t") == "inlineStr":
                        val = words(cell)
                    values.append(brief(val, 55))
                samples.append(values)
            sheets.append({"sheet": brief(s.get("name")), "dimension": extent,
                           "rows": samples})
        return {"worksheets": sheets}


def observe(path):
    ext = path.suffix.lower()
    if path.stat().st_size > 96 << 20:
        return {"status": "size_limit"}
    if ext in {".docx", ".pptx", ".xlsx"}:
        return office(path)
    if ext == ".pdf":
        # No render, external URLs, or user scripts. Cap pipe reads before decoding.
        proc = subprocess.Popen(["pdftotext", "-f", "1", "-l", "2", "-nopgbrk",
                                 str(path), "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            return {"first_two_pages": brief(proc.stdout.read(8192).decode("utf-8", "replace"), 850)}
        finally:
            proc.kill()
            proc.wait()
    if ext in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}:
        with Image.open(path) as img:
            return {"format": img.format, "pixels": list(img.size), "mode": img.mode}
    return {"status": "metadata_only"}


def timeout(*_):
    raise TimeoutError()


def main():
    resource.setrlimit(resource.RLIMIT_AS, (640 << 20, 640 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (28, 30))
    signal.signal(signal.SIGALRM, timeout)
    paths = sorted(p for p in ROOT.iterdir() if not p.is_symlink() and p.is_file())[:64]
    rows = [{"name": p.name} for p in paths]
    payload = {"files": rows}
    while rows and len(encode(payload)) > MAX_JSON - 100:
        rows.pop()
        payload["inventory_truncated"] = True
    deadline = time.monotonic() + 22
    for i, row in enumerate(rows):
        left = deadline - time.monotonic()
        if left <= 0:
            row["status"] = "time_limit"
            continue
        signal.alarm(min(4, math.ceil(left)))
        try:
            detail = observe(paths[i])
        except Exception as e:
            detail = {"status": type(e).__name__}
        finally:
            signal.alarm(0)
        # Share the remaining budget across files, keeping names even on overflow.
        share = max(0, (MAX_JSON - 2 - len(encode(payload))) // (len(rows) - i) - 20)
        if len(encode(detail)) <= share:
            row["view"] = detail
        elif share > 70:
            row["excerpt"] = brief(encode(detail), share // 2)
    while len(encode(payload)) >= MAX_JSON:
        for row in reversed(rows):
            if len(row) > 1:
                row.pop(next(k for k in row if k != "name"))
                break
        else:
            break
    print(encode(payload))


if __name__ == "__main__":
    main()
