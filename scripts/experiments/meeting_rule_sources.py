"""Locate candidate passages in four first-party design deliveries, including embedded slide images."""
import argparse
import hashlib
import json
import posixpath
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SOURCES = [
    "docs/final-reference/0716-v2.pptx",
    "docs/presentations/copilot-unified-20261026/sources/人机共驾手册汇报.pptx",
    "docs/presentations/copilot-unified-20261026/sources/案例库汇报.pptx",
    "docs/设计方案/个人办公及移动办公场景交互设计方案_v2.0.docx",
]
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
TYPES = {
    "D-rule": r"(?<![A-Z0-9])D[-–]?(?:0[1-9]|1[0-4])(?!\d)",
    "six-criteria": r"(?:六|6)(?:个|项|种|大)?(?:评估|评价|判断|判定|评判|核心|关键|设计|分析|决策|调度|风险)*维(?:度)?",
    "fourteen-rules": r"(?:十四|14)(?:条|项|个)?(?:可复用|交互|设计|边界|规范|原则)*规则",
    "eight-questions": r"(?:八|8)(?:个|项)?(?:问题|维度)",
    "sixteen-rules": r"(?:十六|16)(?:条|项|个)?(?:可复用|交互|设计|边界)*规则",
}


def hits(content):
    compact = re.sub(r"\s+", "", unicodedata.normalize("NFKC", content))
    return {k: compact[max(0, m.start()-25):m.end()+50] for k, p in TYPES.items()
            if (m := re.search(p, compact, re.I))}


def rels(z, part):
    folder, base = posixpath.split(part)
    loc = posixpath.join(folder, "_rels", base+".rels")
    if loc not in z.namelist():
        return {}
    return {r.get("Id"): posixpath.normpath(posixpath.join(folder,r.get("Target"))).lstrip("/")
            for r in ET.fromstring(z.read(loc)) if r.get("TargetMode") != "External"}


def text_of(elem):
    return "".join(n.text or "" for n in elem.iter() if n.tag.rsplit("}",1)[-1] == "t")


def extract(src, images, tmp):
    with ZipFile(src) as z:
        units = []
        if src.suffix == ".docx":
            part = "word/document.xml"
            doc = ET.fromstring(z.read(part))
            units = [(f"paragraph-{i}", part, p) for i,p in enumerate(doc.findall(".//{*}p"),1)]
        else:
            main = "ppt/presentation.xml"
            rel = rels(z, main)
            for i,s in enumerate(ET.fromstring(z.read(main)).findall(".//{*}sldIdLst/{*}sldId"),1):
                part = rel[s.attrib[REL+"id"]]
                units.append((f"slide-{i}",part,ET.fromstring(z.read(part))))
                for part2 in rels(z,part).values():
                    if part2.startswith("ppt/notesSlides/") and part2.endswith(".xml"):
                        units.append((f"notes-{i}",part2,ET.fromstring(z.read(part2))))
        entries = []
        for loc,part,el in units:
            txt = text_of(el)
            if not txt and not el.findall(".//{*}blip"):
                continue
            media = []
            links = rels(z,part)
            for b in el.findall(".//{*}blip"):
                name = links.get(b.get(REL+"embed"))
                if not name:
                    continue
                data=z.read(name)
                key=hashlib.sha256(data).hexdigest()
                if key not in images:
                    img = tmp/(key+Path(name).suffix.lower())
                    img.write_bytes(data)
                    images[key] = img
                media.append(key)
            entries.append(dict(location=loc,text_chars=len(txt),text_hits=hits(txt),images=media))
        return entries


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_report",type=Path)
    dest=p.parse_args().new_report
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory() as scratch:
        images={}
        docs={s:{"sha256":hashlib.sha256((ROOT/s).read_bytes()).hexdigest(),
                 "units":extract(ROOT/s,images,Path(scratch))} for s in SOURCES}
        supported=[p for p in images.values() if p.suffix in {".jpg",".jpeg",".png",".bmp",".tif",".tiff"}]
        result=subprocess.run(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File",
            str(Path(__file__).with_name("office_source_image_text.ps1"))],input="".join(str(p)+"\n" for p in supported),
            text=True,encoding="utf-8",capture_output=True,check=True,timeout=360)
        ocr={}
        for line in result.stdout.splitlines():
            r=json.loads(line)
            ocr[Path(r["file"]).stem]=({"error":r["error"]} if "error" in r else
                {"recognized_lines":len(r["lines"]),"hits":hits(" ".join(r["lines"]))})
        for k,img in images.items():
            if k not in ocr:
                ocr[k]={"error":"Unsupported image type" if img not in supported else "Missing OCR return"}
        report=dict(scope="selected local OOXML bodies, slides, note parts and their embedded raster pictures; not meeting attribution",
                    documents=docs,images=ocr)
        with dest.open("x",encoding="utf-8") as f:
            json.dump(report,f,indent=2,ensure_ascii=False)
        print(len(docs),"documents;",len(ocr),"unique images;",sum("error" in x for x in ocr.values()),"unread images")


if __name__=="__main__":
    main()
