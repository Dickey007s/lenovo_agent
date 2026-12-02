"""Bounded OOXML checks. --fix operates only on the supplied candidate directory."""
import argparse
import json
import os
from pathlib import Path
import posixpath
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

from lxml import etree as ET


BASE = "http://schemas.openxmlformats.org/"
W = "{" + BASE + "wordprocessingml/2006/main}"
P = "{" + BASE + "presentationml/2006/main}"
A = "{" + BASE + "drawingml/2006/main}"
REL = BASE + "officeDocument/2006/relationships"
RID = "{" + REL + "}id"
DOC = "word/document.xml"
PRES = "ppt/presentation.xml"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def xml(z, name):
    return ET.fromstring(z.read(name), ET.XMLParser(resolve_entities=False, no_network=True))


def word(z, fix):
    doc = xml(z, DOC)
    tables = list(doc.iter(W + "tbl"))
    require(tables, "no body tables")
    for table in tables:
        props = table.findall(W + "tblPr")
        require(len(props) <= 1, "duplicate table properties")
        if props:
            require(len(props[0].findall(W + "jc")) <= 1, "duplicate alignment")
    def centered(t):
        node = t.find(W + "tblPr/" + W + "jc")
        return node is not None and node.get(W + "val") == "center"
    before = sum(map(centered, tables))
    for table in tables:
        if not centered(table):
            require(table.getparent().tag == W + "body", "non-body or nested table")
            require(table.find(W + "tblPr/" + W + "tblpPr") is None, "floating table")
    if fix and before != len(tables):
        for table in tables:
            if centered(table):
                continue
            props = table.find(W + "tblPr")
            if props is None:
                props = ET.Element(W + "tblPr")
                table.insert(0, props)
            jc = props.find(W + "jc")
            if jc is None:
                jc = ET.Element(W + "jc")
                prior = {W + s for s in ("tblStyle", "tblpPr", "tblOverlap",
                         "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize", "tblW")}
                index = next((i for i, child in enumerate(props) if child.tag not in prior), len(props))
                props.insert(index, jc)
            jc.set(W + "val", "center")
    return ({"all_tables_centered": all(map(centered, tables))},
            {"body_tables": len(tables), "centered_before": before},
            {DOC: doc} if fix and before != len(tables) else {})


def deck(z):
    root = xml(z, PRES)
    rels = xml(z, "ppt/_rels/presentation.xml.rels")
    mapping = {}
    for rel in rels:
        if rel.get("Type") == REL + "/slide":
            require(rel.get("TargetMode", "Internal") == "Internal", "external slide")
            target = rel.attrib["Target"]
            part = posixpath.normpath(posixpath.join("ppt", target)).lstrip("/")
            require(part.startswith("ppt/slides/"), "unexpected slide target")
            require(rel.attrib["Id"] not in mapping, "duplicate relationship")
            mapping[rel.attrib["Id"]] = part
    slides = root.find(P + "sldIdLst")
    require(slides is not None and len(slides) >= 2, "missing ordered slides")
    keys = [(s.attrib["id"], mapping[s.attrib[RID]]) for s in slides if s.tag == P + "sldId"]
    require(len(keys) == len(slides) == len(set(k[0] for k in keys)) ==
            len(set(k[1] for k in keys)), "ambiguous slide identity")
    return root, slides, keys


def ppt(z, source, fix):
    _, _, original = deck(source)
    root, slides, current = deck(z)
    hits = [key for key in original if any(
        "".join(p.itertext(A + "t")).strip() == "\u76ee\u5f55"
        for p in xml(source, key[1]).iter(A + "p"))]
    require(len(hits) == 1, "no unique source contents slide")
    target = hits[0]
    require(set(original) == set(current), "slide identities differ")
    rest_ok = [k for k in original if k != target] == [k for k in current if k != target]
    before = current.index(target)
    changed = fix and rest_ok and before != 1
    if changed:
        node = slides[before]
        slides.remove(node)
        slides.insert(1, node)
    return ({"contents_slide_second": before == 1 or changed, "other_slides_in_source_order": rest_ok},
            {"source_position": original.index(target) + 1, "candidate_position_before": before + 1,
             "slide_count": len(current)}, {PRES: root} if changed else {})


def run(task, inputs, candidates, fix=False):
    task = task.removeprefix("officeval_")
    require(task in {"024", "041"}, "unsupported task")
    ext = ".docx" if task == "024" else ".pptx"
    files = list(candidates.glob("*" + ext))
    require(len(files) == 1, "expected one candidate package")
    path = files[0]
    require(not path.is_symlink(), "symlink candidate")
    require(not path.resolve().is_relative_to(inputs.resolve()), "candidate inside inputs")
    tmp = None
    try:
        with ZipFile(path) as z:
            require(len(z.namelist()) == len(set(z.namelist())), "duplicate ZIP parts")
            if task == "024":
                checks, detail, edits = word(z, fix)
            else:
                sources = list(inputs.glob("*" + ext))
                require(len(sources) == 1, "expected one source presentation")
                with ZipFile(sources[0]) as source:
                    checks, detail, edits = ppt(z, source, fix)
            if edits:
                with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
                    tmp = Path(handle.name)
                with ZipFile(tmp, "w") as out:
                    out.comment = z.comment
                    for info in z.infolist():
                        data = (ET.tostring(edits[info.filename], encoding="UTF-8", xml_declaration=True)
                                if info.filename in edits else z.read(info))
                        out.writestr(info, data)
        if tmp:
            os.replace(tmp, path)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()
    return {"eligible": True, "checks": checks, "detail": detail}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task")
    parser.add_argument("inputs", type=Path)
    parser.add_argument("candidates", type=Path)
    parser.add_argument("--fix", action="store_true")
    args = parser.parse_args()
    try:
        result = run(args.task, args.inputs, args.candidates, args.fix)
    except Exception as exc:
        result = {"eligible": False, "checks": {}, "detail": str(exc)}
    print(json.dumps(result, ensure_ascii=True))
