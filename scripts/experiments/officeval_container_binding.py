"""BIND-01: rename a misplaced generated chart sheet together with its references."""
import argparse
import re
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as ET
from openpyxl import load_workbook

from officeval_differential_witness import BASE, DATA, FULL, M, O, read, sha
from officeval_rg_grade import grade_new
from officeval_fix20_generate03 import dump

PROTOCOL = Path(__file__).resolve().parents[2] / "docs/evidence/DEMO2-FIX20-BIND01-PROTOCOL.md"
SECURE = ET.XMLParser(resolve_entities=False, no_network=True)


def target(instruction):
    names = set(re.findall(r"(?<![A-Za-z0-9_])sheet([1-9]\d*)(?![A-Za-z0-9_])", instruction, re.I))
    if len(names) != 1 or not re.search(r"绘制|画图|制图|作图|创建.{0,8}图表", instruction):
        return None
    return "Sheet" + names.pop()


def bind(source, candidate, name):
    src = load_workbook(source, read_only=True)
    try:
        originals = {s.casefold() for s in src.sheetnames}
    finally:
        src.close()
    wb = load_workbook(candidate)
    try:
        if name.casefold() in originals | {s.casefold() for s in wb.sheetnames}:
            return None, "target-present"
        owners = [s for s in wb if s.title.casefold() not in originals and s._charts]
        if len(owners) != 1:
            return None, "non-unique-generated-owner"
        old = owners[0].title
        charts = len(owners[0]._charts)
    finally:
        wb.close()
    oldq = "'" + old.replace("'", "''") + "'"
    formula = re.compile(r"(" + re.escape(oldq) + "|" + re.escape(old) + r")!(\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)", re.I)
    changed = {}
    rewrites = 0
    buf = BytesIO()
    with ZipFile(candidate) as z, ZipFile(buf, "w") as new:
        for info in z.infolist():
            raw = z.read(info)
            part = info.filename
            if part.endswith(".xml"):
                root = ET.fromstring(raw, SECURE)
                dirty = False
                if part == "xl/workbook.xml":
                    rows = [s for s in root.findall(".//{*}sheet") if s.get("name") == old]
                    if len(rows) != 1:
                        raise ValueError("sheet identity changed")
                    rows[0].set("name", name)
                    dirty = True
                for e in root.iter():
                    if not isinstance(e.tag, str):
                        continue
                    for val in [e.text or "", *e.attrib.values()]:
                        if not any(x.casefold() + "!" in val.casefold() for x in (old, oldq)):
                            continue
                        match = formula.fullmatch(val)
                        if not (re.fullmatch(r"xl/charts/chart\d+\.xml", part)
                                and ET.QName(e).localname == "f" and val == e.text and match):
                            return None, "unsupported-reference"
                        e.text = "'" + name + "'!" + match[2]
                        dirty = True
                        rewrites += 1
                if dirty:
                    raw = ET.tostring(root, encoding="UTF-8")
                    changed[part] = True
            new.writestr(info, raw)
    data = buf.getvalue()
    check = load_workbook(BytesIO(data))
    try:
        assert len(check[name]._charts) == charts and old not in check.sheetnames
    finally:
        check.close()
    with ZipFile(candidate) as before, ZipFile(BytesIO(data)) as after:
        assert before.namelist() == after.namelist()
        assert set(changed) == {n for n in before.namelist() if before.read(n) != after.read(n)}
    return data, dict(old=old, new=name, charts=charts, reference_rewrites=rewrites, changed_parts=sorted(changed))


def generate(out):
    m = read(M)
    rows = []
    for t in m["tasks"]:
        instruction = read(DATA / "tasks" / (t + ".json"))["instruction"]
        name = target(instruction)
        units = m["contracts"][t]["units"]
        row = dict(task=t, target=name, arms={})
        rows.append(row)
        if not name or len(units) != 1:
            continue
        unit = units[0]
        if not (unit.get("base") and unit["name"].endswith(".xlsx") and unit["base"].endswith(".xlsx")):
            continue
        source = DATA / "task_files" / t / unit["base"]
        assert sha(source) == m["inputs"][t][unit["base"]]
        for arm, parent in (("T", BASE / t), ("ST", FULL / "A/tasks" / t)):
            candidate = parent / "delivery" / unit["name"]
            if not candidate.is_file() and arm == "ST":
                parent = BASE / t
                candidate = parent / "delivery" / unit["name"]
            if not candidate.is_file():
                continue
            assert sha(candidate) == read(parent / "result.json")["files"][unit["name"]]
            data, why = bind(source, candidate, name)
            rec = {"parent_sha256": sha(candidate), "source_sha256": sha(source), "effect": why}
            if data is not None:
                dest = out / arm / t / "delivery" / unit["name"]
                dest.parent.mkdir(parents=True, exist_ok=False)
                with dest.open("xb") as f:
                    f.write(data)
                rec["files"] = {dest.name: sha(dest)}
            row["arms"][arm] = rec
    dump(out / "freeze.json", dict(rows=rows, manifest_sha256=sha(M), method_sha256=sha(Path(__file__)), protocol_sha256=sha(PROTOCOL)))


def grade(out):
    frozen = read(out / "freeze.json")
    assert frozen["method_sha256"] == sha(Path(__file__)) and frozen["protocol_sha256"] == sha(PROTOCOL)
    for row in frozen["rows"]:
        for arm, receipt in row["arms"].items():
            if receipt.get("files"):
                t = row["task"]
                folder = out / arm / t
                result = grade_new(t, dict(status="submitted", files=receipt["files"]), folder,
                                   O / "officeval-full-20261123/upstream")
                dump(folder / "grade.json", result)
                print(t, arm, result["normalized"], result.get("grade_error", ""))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["generate", "grade"])
    p.add_argument("out", type=Path)
    args = p.parse_args()
    (generate if args.action == "generate" else grade)(args.out)
