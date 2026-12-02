"""Apply a retail price multiplier in an editable DOCX, preserving its formatting."""

from __future__ import annotations

import argparse
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

PRICE_HEAD = re.compile(r"(?:基础|核算后|标准)?零售价(?:[（(]元[）)])?")
TIER_HEAD = re.compile(r"A[1-9]\d*")
AMOUNT = re.compile(r"(\s*)([0-9]+(?:\.[0-9]+)?)(\s*)")
DOCUMENT_PART = "word/document.xml"


def cells(row):
    return row.findall(qn("w:tc"))


def label(cell) -> str:
    return "".join(node.text or "" for node in cell.iter(qn("w:t"))).strip()


def multiply(source: Path, output: Path, factor: Decimal, *, whole_yuan: bool = False) -> int:
    if source.resolve() == output.resolve() or output.exists():
        raise ValueError("Use a new output file; do not overwrite the source or another result")
    document = Document(source)
    edits = 0
    for table in document.element.body.iter(qn("w:tbl")):
        rows = table.findall(qn("w:tr"))
        if not rows:
            continue
        labels = [label(cell) for cell in cells(rows[0])]
        targets = [i for i, header in enumerate(labels)
                   if PRICE_HEAD.fullmatch(header) or ("标准零售价" in labels and TIER_HEAD.fullmatch(header))]
        if not targets:
            continue
        for row in rows[1:]:
            row_cells = cells(row)
            if len(row_cells) != len(labels):
                raise ValueError("A target price row has an unsupported merged-cell shape")
            for column in targets:
                cell = row_cells[column]
                pieces = [node for node in cell.iter(qn("w:t")) if node.text]
                if not pieces:
                    continue
                if len(pieces) != 1 or (match := AMOUNT.fullmatch(pieces[0].text)) is None:
                    raise ValueError("A targeted retail price is not a single editable amount")
                amount = Decimal(match[2]) * factor
                if whole_yuan:
                    amount = amount.quantize(Decimal(1), rounding=ROUND_HALF_UP)
                rendered = format(amount, "f")
                if "." in rendered:
                    rendered = rendered.rstrip("0").rstrip(".")
                pieces[0].text = match[1] + rendered + match[3]
                edits += 1
    if edits == 0:
        raise ValueError("No native retail price cells were identified")
    xml = etree.tostring(document.element, encoding="UTF-8", xml_declaration=True, standalone=True)
    with ZipFile(source) as original, ZipFile(output, "x") as result:
        for member in original.infolist():
            result.writestr(member, xml if member.filename == DOCUMENT_PART else original.read(member))
    return edits


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--factor", required=True, type=Decimal)
    parser.add_argument("--whole-yuan", action="store_true")
    args = parser.parse_args()
    edits = multiply(args.input, args.output, args.factor, whole_yuan=args.whole_yuan)
    print(f"Changed {edits} editable price cells")
