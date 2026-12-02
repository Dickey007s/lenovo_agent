"""Read-only source-grounded audit and conservative grouping of failed requirements."""
import json
import sys
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if __package__:
    from . import officeval_rg_office as office, officeval_rg_slides as slides
else:
    import officeval_rg_office as office
    import officeval_rg_slides as slides


PARTS = {
    ".docx": ("word/document.xml", "document", "wordprocessingml/2006/main"),
    ".xlsx": ("xl/workbook.xml", "workbook", "spreadsheetml/2006/main"),
    ".pptx": ("ppt/presentation.xml", "presentation", "presentationml/2006/main"),
}


def _package(path):
    if not path.is_file():
        return "fail", "expected output file absent"
    part, root, ns = PARTS[path.suffix.lower()]
    try:
        with ZipFile(path) as z:
            if len(z.infolist()) > 10000 or sum(x.file_size for x in z.infolist()) > 256 << 20:
                return "unknown", "package exceeds bounded verification"
            if len(z.namelist()) != len(set(z.namelist())):
                return "fail", "duplicate package member names"
            types = ET.fromstring(z.read("[Content_Types].xml"))
            rels = ET.fromstring(z.read("_rels/.rels"))
            main = ET.fromstring(z.read(part))
            linked = any(e.get("Type", "").endswith("/officeDocument")
                         and e.get("Target", "").lstrip("/") == part and e.get("TargetMode") != "External" for e in rels)
            declared = any(e.get("PartName") == "/" + part for e in types)
            proper = main.tag == "{http://schemas.openxmlformats.org/" + ns + "}" + root
            if not (linked and declared and proper):
                return "fail", "main part declaration, relationship or XML root does not match target format"
    except (OSError, ValueError, KeyError, ET.ParseError, RuntimeError) as exc:
        return "fail", f"unreadable Office package ({type(exc).__name__})"
    except Exception as exc:
        from zipfile import BadZipFile
        if isinstance(exc, BadZipFile):
            return "fail", "invalid ZIP container"
        raise
    return "pass", "expected main Office XML part declared, linked and parseable; not a semantic check"


def audit(k: str, inputs: Path, delivery: Path, units: list) -> list:
    inputs, delivery = Path(inputs), Path(delivery)
    rows = []
    for i, unit in enumerate(units, 1):
        name = unit["name"]
        path = delivery / name
        state, observed = _package(path)
        prefix = f"{k}.{i}."
        rows.append(dict(id=prefix + "package", goal="交付指定名称、格式及可解析主文档",
                         target=name, region="document", state=state, observed=observed))
        is_slide = path.suffix.lower() == ".pptx"
        evaluator = slides if is_slide else office
        # Inspect the original only to enumerate immutable slide-note requirements
        # when the actual file is unreadable; never transfer its pass/fail states.
        root = inputs if is_slide and state != "pass" else delivery
        for r in evaluator.evaluate(k, inputs, root, [unit]):
            rid = r["id"] if is_slide else r["id"].removeprefix(f"{k}.1.")
            row = dict(r, id=prefix + rid)
            if state != "pass":
                row.update(state="unknown", observed="no structurally verified output to assess", region="document")
            rows.append(row)
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate requirement identifiers")
    return rows


def groups(rows, units, kind):
    """Unknown and passed requirements are never dispatched as repair work."""
    failed = [r for r in rows if r["state"] == "fail"]
    if kind == "coupled":
        return [failed] if failed else []
    by_target = defaultdict(list)
    for row in failed:
        by_target[row["target"]].append(row)
    batches = []
    for u in units:
        target = by_target[u["name"]]
        if any(r["region"] == "document" for r in target):
            batches.append(target)
        else:
            by_region = defaultdict(list)
            for r in target:
                by_region[r["region"]].append(r)
            batches.extend(by_region.values())
    return batches


if __name__ == "__main__":
    key, source, output = sys.argv[1:]
    contracts = json.loads(Path(__file__).with_name("officeval_wo02_contracts.json").read_text(encoding="utf-8"))
    print(json.dumps(audit(key, Path(source), Path(output), contracts[key]["units"]), ensure_ascii=True))
