"""Conservative, deterministic Office deliverable selector for the fixed panel."""
from __future__ import annotations

import csv
import json
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

MAX_MEMBERS = 10_000
MAX_UNCOMPRESSED = 128 << 20
MAX_CELLS = 1_000_000
OFFICE_EXTS = {".docx", ".pptx", ".xlsx"}
TEXT_EXTS = {".txt", ".md", ".csv", ".json"}


def _inventory(root: Path) -> tuple[dict[str, Path], list[str]]:
    found: dict[str, Path] = {}
    collisions: list[str] = []
    if not root.is_dir():
        return found, collisions
    for path in root.rglob("*"):
        if path.is_symlink():
            continue
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            key = rel.casefold()
            if key in found:
                collisions.append(rel)
            else:
                found[key] = path
    return found, collisions


def _package_guard(path: Path) -> None:
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        if len(infos) > MAX_MEMBERS or sum(x.file_size for x in infos) > MAX_UNCOMPRESSED:
            raise OverflowError("package_bound_exceeded")
        if len({x.filename for x in infos}) != len(infos):
            raise ValueError("duplicate_package_members")


def _read_file(path: Path) -> dict[str, Any]:
    ext = path.suffix.casefold()
    if ext in TEXT_EXTS:
        if ext == ".json":
            value = json.loads(path.read_text(encoding="utf-8-sig"))
            return {"text": json.dumps(value, ensure_ascii=False)}
        if ext == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            return {"text": "\n".join(",".join(row) for row in rows)}
        return {"text": path.read_text(encoding="utf-8-sig")}
    if ext == ".docx":
        _package_guard(path)
        with zipfile.ZipFile(path) as zf:
            xml = ET.fromstring(zf.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs = ["".join(node.text or "" for node in p.findall(".//w:t", ns))
                      for p in xml.findall(".//w:p", ns)]
        return {"text": "\n".join(paragraphs), "regions": {"document": paragraphs},
                "pages": None}
    if ext == ".pptx":
        _package_guard(path)
        from pptx import Presentation
        from pptx.enum.shapes import PP_PLACEHOLDER
        prs = Presentation(path)
        if len(prs.slides) > 2_000:
            raise OverflowError("slide_count_bound_exceeded")
        slides: dict[str, list[str]] = {}
        titles: dict[str, str] = {}
        for i, slide in enumerate(prs.slides, 1):
            key = f"slide:{i}"
            texts: list[str] = []
            for shape in slide.shapes:
                if shape.has_text_frame:
                    texts.extend(p.text for p in shape.text_frame.paragraphs)
                if shape.has_table:
                    for row in shape.table.rows:
                        texts.extend(cell.text for cell in row.cells)
                if shape.is_placeholder and shape.placeholder_format.type in {
                    PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE
                }:
                    titles[key] = shape.text.strip()
            slides[key] = texts
        return {"text": "\n".join(t for values in slides.values() for t in values),
                "regions": slides, "titles": titles, "slide_count": len(prs.slides)}
    if ext == ".xlsx":
        _package_guard(path)
        import openpyxl
        wb = openpyxl.load_workbook(path, data_only=False, read_only=False, keep_links=False)
        try:
            sheets, formulas, charts, text = {}, [], 0, []
            cell_total = 0
            for ws in wb.worksheets:
                if ws.max_row * ws.max_column > MAX_CELLS:
                    raise OverflowError("worksheet_cell_bound_exceeded")
                charts += len(ws._charts)
                vals = []
                for row in ws.iter_rows():
                    for cell in row:
                        cell_total += 1
                        if cell_total > MAX_CELLS:
                            raise OverflowError("workbook_cell_bound_exceeded")
                        if cell.value is None:
                            continue
                        value = str(cell.value)
                        vals.append(value)
                        text.append(value)
                        if cell.data_type == "f":
                            formulas.append(value)
                sheets[ws.title] = vals
            return {"text": "\n".join(text), "regions": {f"sheet:{k}": v for k, v in sheets.items()},
                    "sheets": list(wb.sheetnames), "formulas": formulas, "charts": charts}
        finally:
            wb.close()
    raise NotImplementedError("unsupported_format")


def _checks_from_contract(units: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    checks: list[dict[str, Any]] = []
    unknown: list[dict[str, str]] = []
    containers = units if isinstance(units, dict) else {}
    raw = containers.get("checks", [])
    if not raw:
        seq = units if isinstance(units, list) else containers.get("units", [])
        raw = [c for u in seq if isinstance(u, dict) for c in u.get("checks", [])]
    for i, spec in enumerate(raw, 1):
        if not isinstance(spec, dict):
            continue
        # These are the existing RG/HG compiled contract fields, not guessed
        # instructions: id, target, region, kind, value, count, old, goal.
        kind = spec.get("kind")
        if kind in {"contains", "absent", "count", "sheet_exists", "slide_count", "sheet_count", "slide_title"}:
            checks.append(dict(spec))
        elif kind == "replace":
            unknown.append({"id": str(spec.get("id", f"check.{i}")),
                            "reason": "replacement requires source paragraph binding unavailable to selector"})
        else:
            unknown.append({"id": str(spec.get("id", f"check.{i}")),
                            "reason": "unsupported or uncompiled contract check"})
    return checks, unknown


def _check_state(check: dict[str, Any], docs: dict[str, dict[str, Any]]) -> tuple[str, str]:
    target = str(check.get("target", "")).casefold()
    doc = docs.get(target)
    if doc is None:
        return "fail", "required target is unavailable or unparseable"
    kind, value, region = check.get("kind"), str(check.get("value", "")), check.get("region", "document")
    if kind == "slide_count":
        return ("pass", "native slide count matches") if doc.get("slide_count") == check.get("count") else ("fail", "native slide count differs")
    if kind == "sheet_count":
        count = len(doc.get("sheets", []))
        return ("pass", "native worksheet count matches") if count == check.get("count") else ("fail", "native worksheet count differs")
    if kind == "sheet_exists":
        ok = value in doc.get("sheets", [])
        return ("pass", "exact worksheet name exists") if ok else ("fail", "exact worksheet name absent")
    if kind == "slide_title":
        title = doc.get("titles", {}).get(region)
        if title is None:
            return "unknown", "no native title placeholder to verify"
        return ("pass", "native title matches") if title.strip() == value.strip() else ("fail", "native title differs")
    values = doc.get("regions", {}).get(region) if region != "document" else doc.get("text")
    if values is None:
        return "unknown", "requested region unavailable"
    joined = "\n".join(values) if isinstance(values, list) else str(values)
    count = joined.count(value) if value else 0
    if kind == "contains":
        ok = count > 0
    elif kind == "absent":
        ok = count == 0
    elif kind == "count":
        ok = count == check.get("count")
    else:
        return "unknown", "unsupported check"
    return ("pass", f"native literal occurrence count {count}") if ok else ("fail", f"native literal occurrence count {count}")


def _audit(root: Path, expected: dict[str, str], checks: list[dict[str, Any]]) -> dict[str, Any]:
    files, collisions = _inventory(root)
    expected_keys = set(expected)
    actual_keys = set(files)
    missing = sorted(expected_keys - actual_keys)
    unexpected = sorted(actual_keys - expected_keys)
    parsed: dict[str, dict[str, Any]] = {}
    errors: dict[str, str] = {}
    for key, path in files.items():
        if key not in expected_keys:
            continue
        try:
            if path.suffix.casefold() not in OFFICE_EXTS | TEXT_EXTS:
                raise NotImplementedError("unsupported_format")
            if key in expected and path.name.casefold() != expected[key].casefold():
                raise ValueError("filename_mismatch")
            parsed[key] = _read_file(path)
        except Exception as exc:
            errors[key] = f"{type(exc).__name__}:{exc}"
    rows = []
    for i, (key, name) in enumerate(sorted(expected.items()), 1):
        state = "pass" if key in parsed else ("unknown" if key in errors and "bound_exceeded" in errors[key] else "fail")
        rows.append({"id": f"package.{i}", "target": name, "state": state,
                     "detail": "named required file is complete and parseable" if state == "pass" else errors.get(key, "required file missing")})
    check_rows = []
    for check in checks:
        state, detail = _check_state(check, parsed)
        check_rows.append({"id": str(check.get("id", f"check.{len(check_rows)+1}")), "target": check.get("target"),
                           "state": state, "detail": detail})
    complete = bool(expected) and not missing and not unexpected and not collisions and all(r["state"] == "pass" for r in rows)
    return {"files": sorted(actual_keys), "missing": missing, "unexpected": unexpected,
            "collisions": collisions, "parse_errors": errors, "deliverables": rows,
            "checks": check_rows, "complete": complete}


def choose(instruction: str, units: Any, seed_dir: str | Path,
           candidate_dir: str | Path) -> dict[str, Any]:
    """Select only complete, parseable outputs with a verifiable improvement."""
    del instruction  # Instructions are not mined for speculative requirements.
    unit_seq = units.get("units", []) if isinstance(units, dict) else units
    if not isinstance(unit_seq, list):
        unit_seq = []
    expected: dict[str, str] = {}
    for unit in unit_seq:
        if isinstance(unit, dict) and isinstance(unit.get("name"), str):
            name = Path(unit["name"]).as_posix()
            expected[name.casefold()] = name
    checks, check_unknown = _checks_from_contract(units)
    # Fallback is allowed only for older contracts without units; baseline
    # inventory becomes the deliverable manifest, never an improvement signal.
    if not expected:
        base_files, _ = _inventory(Path(seed_dir))
        expected = {k: Path(v).name for k, v in base_files.items()}
    before = _audit(Path(seed_dir), expected, checks)
    after = _audit(Path(candidate_dir), expected, checks)
    old = {r["id"]: r["state"] for r in before["deliverables"] + before["checks"]}
    new = {r["id"]: r["state"] for r in after["deliverables"] + after["checks"]}
    newly_usable = [i for i, state in new.items() if i.startswith("package.") and state == "pass" and old.get(i) != "pass"]
    newly_satisfied = [i for i, state in new.items() if i.startswith("check.") and state == "pass" and old.get(i) != "pass"]
    regressed = [i for i, state in old.items() if state == "pass" and new.get(i) != "pass"]
    reasons = []
    if not after["complete"]:
        reasons.append("candidate_incomplete_or_unparseable")
    if regressed:
        reasons.append("regresses_satisfied_checks")
    if not (newly_usable or newly_satisfied):
        reasons.append("no_verifiable_improvement")
    return {"accepted": not reasons, "checks": {"before": before["checks"], "after": after["checks"],
            "deliverables_before": before["deliverables"], "deliverables_after": after["deliverables"],
            "newly_usable": newly_usable, "newly_satisfied": newly_satisfied,
            "additions": newly_usable + newly_satisfied, "regressed": regressed},
            "rejection_reasons": reasons, "unknown": check_unknown + [
                {"id": "semantic_correctness", "reason": "literal/native structure checks do not establish meaning or correctness"},
                {"id": "docx_page_count", "reason": "DOCX pagination depends on rendering environment and is not inferred"},
                {"id": "visual_layout", "reason": "not measured by this file-level selector"}]}
