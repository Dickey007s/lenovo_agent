"""Checkpoint writer for generated Office mutations, ONLY inside the OfficeVal sandbox.

This module is not a Python sandbox. The caller owns OS isolation, quotas,
network denial, timeout and independent collection of declared delivery files.
"""

import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import zipfile
from xml.etree import ElementTree


ROOTS = {
    ".docx": ("word/document.xml", "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}document"),
    ".xlsx": ("xl/workbook.xml", "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}workbook"),
    ".pptx": ("ppt/presentation.xml", "{http://schemas.openxmlformats.org/presentationml/2006/main}presentation"),
}


def filename(value):
    if not isinstance(value, str) or value in {"", ".", ".."} or any(c in value for c in ("/", "\\", ":", "\0")):
        raise ValueError("expected a basename")
    return value


def ownership(units):
    if isinstance(units, dict):
        units = [{"target": k, "base": v} for k, v in units.items()]
    result = {}
    for unit in units:
        if isinstance(unit, str):
            unit = {"target": unit, "base": unit}
        name = filename(unit.get("target", unit.get("name")))
        base = unit.get("base", name)
        if name in result or Path(name).suffix.lower() not in ROOTS:
            raise ValueError("duplicate or unsupported owned target: " + name)
        result[name] = filename(base) if base is not None else None
    return result


def open_object(suffix, data):
    stream = io.BytesIO(data) if data is not None else None
    if suffix == ".docx":
        from docx import Document
        return Document(stream)
    if suffix == ".pptx":
        from pptx import Presentation
        return Presentation(stream)
    from openpyxl import Workbook, load_workbook
    return load_workbook(stream) if stream else Workbook()


def serialize(obj):
    stream = io.BytesIO()
    obj.save(stream)
    return stream.getvalue()


def fingerprint(data, suffix):
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        members = package.namelist()
        if len(set(members)) != len(members):
            raise ValueError("duplicate package members")
        entry, tag = ROOTS[suffix]
        if ElementTree.fromstring(package.read(entry)).tag != tag:
            raise ValueError("incorrect Office document root")
        return tuple((n, hashlib.sha256(package.read(n)).digest()) for n in sorted(members)
                     if not n.endswith("/") and n not in {"docProps/core.xml", "docProps/app.xml"})


class Diagnostics(io.TextIOBase):
    def __init__(self):
        self.text = ""

    def write(self, s):
        self.text += s[:max(0, 2048 - len(self.text))]
        return len(s)


def apply_edit(edit, owners, source_dir, out_dir):
    name = filename(edit["target"])
    if name not in owners:
        raise ValueError("not an owned target")
    target = out_dir / name
    base = owners[name]
    src = source_dir / base if base is not None else None
    if target.is_symlink() or (src is not None and src.is_symlink()):
        raise ValueError("symlink not allowed")
    previous = target.read_bytes() if target.exists() else src.read_bytes() if src else None
    suffix = target.suffix.lower()
    obj = open_object(suffix, previous)
    # Compare to the library's own pre-edit serialization, not just input ZIP
    # bytes: libraries rewrite unchanged Office packages on load/save.
    unchanged = {fingerprint(serialize(obj), suffix)}
    if previous is not None:
        unchanged.add(fingerprint(previous, suffix))
    body = edit["mutation"]
    if not isinstance(body, str) or not body.strip():
        raise ValueError("missing mutation body")
    namespace = {"Path": Path}
    exec(compile("def mutate(obj, source_dir, target):\n" + textwrap.indent(body, "    "),
                 "<office-mutation>", "exec"), namespace)
    result = namespace["mutate"](obj, source_dir, target)
    if result is not None and not isinstance(result, bytes):
        raise ValueError("mutation must return None or Office package bytes")
    candidate = serialize(obj) if result is None else result
    if fingerprint(candidate, suffix) in unchanged:
        return "unchanged"
    # Also re-open raw bytes via the format-specific library to reject a ZIP
    # with a plausible main XML part but missing package relationships.
    if result is not None:
        open_object(suffix, candidate)
    with tempfile.NamedTemporaryFile(dir=out_dir, suffix=".tmp", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(candidate)
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return "saved"


def run(units, payload, source_dir=Path("/input"), out_dir=Path("/out")):
    owners = ownership(units)
    edits = payload.get("edits")
    if not isinstance(edits, list) or not edits:
        raise ValueError("expected nonempty edits list")
    receipts = []
    for edit in edits:
        diag = Diagnostics()
        receipt = {"target": edit.get("target") if isinstance(edit, dict) else None}
        try:
            with contextlib.redirect_stdout(diag), contextlib.redirect_stderr(diag):
                receipt["status"] = apply_edit(edit, owners, source_dir, out_dir)
        except Exception as exc:
            receipt.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:600])
        if diag.text:
            receipt["diagnostic"] = diag.text
        receipts.append(receipt)
    return receipts


if __name__ == "__main__":
    print(json.dumps({"receipts": run(json.loads(sys.argv[1]), json.load(sys.stdin))},
                     ensure_ascii=False))
