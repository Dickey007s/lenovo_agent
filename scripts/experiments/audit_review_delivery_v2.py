"""Verify receipt copies against both the original ZIP and the unpacked meeting handoff."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from .build_design_review_bundle import BOOK, ROOT, sha, workbook_targets


def audit(old, new, extracted):
    with ZipFile(old) as a, ZipFile(new) as b:
        if a.testzip() or b.testzip():
            raise ValueError("archive CRC mismatch")
        fixed = sorted(k for k in a.namelist() if k not in ("index.html", "manifest.json"))
        changes = [k for k in fixed if a.read(k) != b.read(k)]
        if set(changes) - {"review/meeting.html"}:
            raise ValueError("v1 original or unreviewed supplement changed: " + str(changes))
        def screens(data):
            m = re.search(rb'<script type="application/json" id="data">(.*?)</script>',data,re.S)
            if not m: raise ValueError("missing replay data")
            return json.loads(m[1])
        if screens(a.read("review/meeting.html")) != screens(b.read("review/meeting.html")):
            raise ValueError("five-screen scenario changed")
        manifest = json.loads(b.read("manifest.json"))
        names = set(b.namelist())
        if {r["path"] for r in manifest["records"]} | {"manifest.json"} != names:
            raise ValueError("unexpected archive member")
        for r in manifest["records"]:
            if sha(b.read(r["path"])) != r["sha256"] or sha((extracted/r["path"]).read_bytes()) != r["sha256"]:
                raise ValueError("delivery hash mismatch: " + r["path"])
        data = b.read(BOOK)
        if data != (ROOT/BOOK).read_bytes():
            raise ValueError("workbook changed")
        links = workbook_targets(BytesIO(data))
        if not set(links) <= names:
            raise ValueError("workbook evidence missing inside archive")
        undecided = []
        with ZipFile(BytesIO(data)) as book:
            for n, expected in [(2,21),(3,69)]:
                sheet = ET.fromstring(book.read(f"xl/worksheets/sheet{n}.xml"))
                cells = {c.get("r"):c for c in sheet.findall(".//{*}c")}
                for i in range(2,expected+2):
                    for col in "GHIJ":
                        cell = cells[col+str(i)]
                        if len(cell):
                            raise ValueError("nonblank reviewer column: " + col+str(i))
                    check = cells["K"+str(i)]
                    if check.find("{*}f") is None or check.findtext("{*}v") != "未登记":
                        raise ValueError("unexpected cached review status")
                undecided.append(expected)
        return dict(source_commit=manifest["source_commit"],originals=sum(p.startswith("original/") for p in fixed),
                    unchanged_v1_files=len(fixed)-len(changes),updated_replay_templates=changes,manifest_records=len(manifest["records"]),
                    workbook_links=len(links),workbook_targets=len(set(links)),blank_rows=undecided,
                    old_sha256=sha(old.read_bytes()),new_sha256=sha(new.read_bytes()),zip_bytes=new.stat().st_size)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("old","new","extracted","out"): p.add_argument(name,type=Path)
    args=p.parse_args()
    result=audit(args.old,args.new,args.extracted)
    with args.out.open("x",encoding="utf-8") as out: json.dump(result,out,indent=2)
    print(result)
