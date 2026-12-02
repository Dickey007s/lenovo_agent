"""Probe OfficeVal's Windows rendering prerequisite using only a local blank document."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def probe(output: Path) -> None:
    import win32com.client
    from pypdf import PdfReader

    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    marker = "OfficeVal local render probe"
    docx, pdf = output / "native.docx", output / "render.pdf"
    app = win32com.client.DispatchEx("Word.Application")
    document = None
    try:
        app.Visible = False
        app.DisplayAlerts = 0
        app.AutomationSecurity = 3
        version = str(app.Version)
        document = app.Documents.Add()
        document.Content.Text = marker
        document.SaveAs2(str(docx), FileFormat=12)
        document.Close(False)
        document = None
        document = app.Documents.Open(str(docx), ReadOnly=True, AddToRecentFiles=False)
        document.Repaginate()
        document.ExportAsFixedFormat(str(pdf), 17)
    finally:
        try:
            if document is not None:
                document.Close(False)
        finally:
            app.Quit(False)
    pages = PdfReader(pdf).pages
    if len(pages) != 1 or marker not in " ".join(pages[0].extract_text().split()):
        raise ValueError("Word export did not preserve the probe text on one page")
    result = {"kind": "host_render_probe_not_agent_score", "word_version": version,
              "pages": len(pages), "marker_verified": True,
              "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (docx, pdf)}}
    with (output / "receipt.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_output_dir", type=Path)
    probe(parser.parse_args().new_output_dir)
