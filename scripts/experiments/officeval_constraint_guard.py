"""Compare a bounded, independent preservation property with the frozen draft."""
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from lxml import etree


def numeric(s):
    try:
        return Decimal(s.strip().replace(",", "")).is_finite()
    except InvalidOperation:
        return False


def signature(path, key):
    with ZipFile(path) as z:
        def texts(part):
            info = z.getinfo(part)
            if info.file_size > 20_000_000:
                raise ValueError("oversize part")
            doc = etree.fromstring(z.read(info), etree.XMLParser(resolve_entities=False, no_network=True))
            return doc.xpath("//*[local-name()='t']/text()")
        if key.endswith("041"):
            parts = sorted(n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n))
            return {p: "".join(texts(p)) for p in parts}
        ts = texts("word/document.xml")
        return "".join(t for t in ts if not (key.endswith("033") and numeric(t)))


def compare(original, proposal, key):
    names = sorted(p.name for p in original.iterdir() if p.is_file())
    if not names or names != sorted(p.name for p in proposal.iterdir()):
        return False
    return all(signature(original / n, key) == signature(proposal / n, key) for n in names)


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[1])))
