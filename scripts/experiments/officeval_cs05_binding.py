"""Audit native Excel chart binding for the preregistered OfficeVal 100 case."""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
import shutil
import zipfile
from io import BytesIO
from xml.etree import ElementTree
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.utils.cell import range_boundaries

try:
    from scripts.experiments.officeval_cs_audit import verify as verify_finance_cs01
    from scripts.experiments.officeval_cs_survey import verify as verify_survey_cs01
except ModuleNotFoundError:
    from officeval_cs_audit import verify as verify_finance_cs01
    from officeval_cs_survey import verify as verify_survey_cs01


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "outputs/ov-full-data/task_files/officeval_100/工作簿1.xlsx"
OUT = ROOT / "outputs/officeval-cs05-20261125"
EVIDENCE = ROOT / "docs/evidence/DEMO2-CS05-RESULTS-20261125.md"
TASK_ID = "officeval_100"
EXPECTED = {
    "综管科": ("I", [3, 7]),
    "服务科": ("J", [3, 7]),
    "核验数量": ("L", [3, 7]),
}
CATEGORY = ("H", [3, 7])
TOTAL = ("K", [3, 7])
DELIVERY_ROOTS = [
    "outputs/officeval-full-20261123/whole-single-v1",
    "outputs/officeval-full-20261123/whole-single-v2",
    "outputs/officeval-full-20261123/whole-single-v3",
    "outputs/officeval-full-20261123/whole-delegate-v3",
    "outputs/officeval-hg20-20261124/B",
    "outputs/officeval-hg20-20261124/D",
    "outputs/officeval-hg20-20261124/F",
    "outputs/officeval-hg20-20261124/S",
    "outputs/officeval-core20-20261124/contract",
    "outputs/officeval-core20-20261124/repair_proposal",
    "outputs/officeval-core20-20261124/repair_proposal_carried",
    "outputs/officeval-core20-20261124/repair_proposal_grounded",
    "outputs/officeval-core20-20261124/self_contract",
]
REF_RE = re.compile(
    r"^(?:'((?:[^']|'')+)'|([^!]+))!\$?([A-Z]{1,3})\$?(\d+)"
    r"(?::\$?([A-Z]{1,3})\$?(\d+))?$"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cell_vector(workbook, formula: str | None) -> list:
    if not formula:
        raise ValueError("missing direct cell reference")
    match = REF_RE.fullmatch(formula)
    if not match:
        raise ValueError(f"unsupported reference: {formula}")
    sheet = (match.group(1) or match.group(2)).replace("''", "'")
    start_col, start_row, end_col, end_row = match.group(3), int(match.group(4)), match.group(5), match.group(6)
    if sheet not in workbook.sheetnames:
        raise ValueError(f"unknown worksheet: {sheet}")
    end_col = end_col or start_col
    end_row = int(end_row or start_row)
    min_col, min_row, max_col, max_row = range_boundaries(f"{start_col}{start_row}:{end_col}{end_row}")
    if min_col != max_col and min_row != max_row:
        raise ValueError("only one-dimensional ranges are supported")
    ws = workbook[sheet]
    return [
        ws.cell(row=row, column=col).value
        for row in range(min_row, max_row + 1)
        for col in range(min_col, max_col + 1)
    ]


def formula_of(node, prefer: tuple[str, ...]) -> str | None:
    for name in prefer:
        value = getattr(node, name, None)
        if value is not None and getattr(value, "f", None):
            return value.f
    return None


def series_label(workbook, series) -> tuple[str | None, str | None]:
    title = getattr(series, "tx", None)
    formula = formula_of(title, ("strRef", "numRef")) if title is not None else None
    if formula:
        values = cell_vector(workbook, formula)
        return (str(values[0]) if values else None), formula
    value = getattr(title, "v", None) if title is not None else None
    return (str(value) if value is not None else None), None


def chart_plots(chart):
    return list(getattr(chart, "_charts", [])) or [chart]


def chart_inventory(workbook):
    inventory = []
    for ws in workbook.worksheets:
        for chart_index, chart in enumerate(ws._charts):
            plots = []
            for plot_index, plot in enumerate(chart_plots(chart)):
                grouping_value = getattr(plot, "grouping", None)
                grouping = getattr(grouping_value, "val", grouping_value)
                plot_type = type(plot).__name__
                direction = getattr(plot, "type", None)
                series_rows = []
                for series_index, series in enumerate(getattr(plot, "ser", [])):
                    label, label_ref = series_label(workbook, series)
                    value_ref = formula_of(getattr(series, "val", None), ("numRef", "strRef"))
                    cat_ref = formula_of(getattr(series, "cat", None), ("strRef", "numRef", "multiLvlStrRef"))
                    series_rows.append({
                        "series_index": series_index,
                        "label": label,
                        "label_ref": label_ref,
                        "value_ref": value_ref,
                        "category_ref": cat_ref,
                    })
                plots.append({"plot_index": plot_index, "plot_type": plot_type, "direction": direction, "grouping": grouping, "series": series_rows})
            inventory.append({"sheet": ws.title, "chart_index": chart_index, "plots": plots})
    return inventory


def _expected(workbook):
    ws = workbook["Sheet1"]
    cats = [ws[f"{CATEGORY[0]}{r}"].value for r in range(3, 8)]
    values = {
        label: [ws[f"{col}{r}"].value for r in range(3, 8)]
        for label, (col, _) in EXPECTED.items()
    }
    totals = [ws[f"{TOTAL[0]}{r}"].value for r in range(3, 8)]
    return cats, values, totals


def source_region_diff(original, candidate):
    a, b = original["Sheet1"], candidate["Sheet1"]
    changed = []
    for row in range(1, max(a.max_row, b.max_row) + 1):
        for col in range(1, max(a.max_column, b.max_column) + 1):
            av, bv = a.cell(row, col).value, b.cell(row, col).value
            if av != bv:
                changed.append(a.cell(row, col).coordinate)
    return changed


def _series_audit(workbook, plots, expected_categories, expected_values, expected_totals):
    seen = {}
    references_resolved = True
    semantic_errors = []
    actual_categories = []
    grouping_summary = []
    actual_count = 0
    source_bound = True
    source_errors = []
    references_have_data = True
    series_checks = []
    for plot in plots:
        grouping_summary.append({"plot_type": plot["plot_type"], "direction": plot.get("direction"), "grouping": plot["grouping"], "series_count": len(plot["series"])})
        for series in plot["series"]:
            actual_count += 1
            try:
                cats = cell_vector(workbook, series["category_ref"])
                vals = cell_vector(workbook, series["value_ref"])
            except (ValueError, TypeError, KeyError) as exc:
                references_resolved = False
                references_have_data = False
                semantic_errors.append(f"{series['label']}: {exc}")
                continue
            if any(x is None for x in cats + vals):
                references_have_data = False
            if actual_categories and cats != actual_categories:
                semantic_errors.append("series category vectors disagree")
            elif not actual_categories:
                actual_categories = cats
            label = series["label"]
            if label not in expected_values:
                semantic_errors.append(f"unexpected series label: {label}")
                series_checks.append({
                    "label": label,
                    "value_ref": series["value_ref"],
                    "category_ref": series["category_ref"],
                    "values": vals,
                    "categories": cats,
                    "values_match_frozen_source": False,
                    "values_match_frozen_total": label == "合计" and vals == expected_totals,
                    "direct_source_ref": False,
                    "status": "unexpected_series",
                })
                continue
            if label in seen:
                semantic_errors.append(f"duplicate series label: {label}")
            seen[label] = {"values": vals, "value_ref": series["value_ref"], "category_ref": series["category_ref"]}
            if vals != expected_values[label]:
                semantic_errors.append(f"values do not match frozen source for {label}")
            if cats != expected_categories:
                semantic_errors.append(f"categories do not match frozen source for {label}")
            if not _is_exact_source_ref(series["value_ref"], EXPECTED[label][0], 3, 7):
                source_bound = False
                source_errors.append(f"{label} values are not directly bound to the frozen source column")
            if not _is_exact_source_ref(series["category_ref"], CATEGORY[0], 3, 7):
                source_bound = False
                source_errors.append("categories are not directly bound to the frozen source column")
            series_checks.append({
                "label": label,
                "value_ref": series["value_ref"],
                "category_ref": series["category_ref"],
                "values": vals,
                "categories": cats,
                "values_match_frozen_source": vals == expected_values[label],
                "categories_match_frozen_source": cats == expected_categories,
                "direct_source_ref": _is_exact_source_ref(series["value_ref"], EXPECTED[label][0], 3, 7)
                and _is_exact_source_ref(series["category_ref"], CATEGORY[0], 3, 7),
                "status": "expected_series",
            })
    missing = sorted(set(expected_values) - set(seen))
    if missing:
        semantic_errors.append("missing expected series: " + ", ".join(missing))
    stack_ok = any(
        plot["plot_type"] == "BarChart" and plot.get("direction") == "col" and plot["grouping"] == "stacked"
        and {series["label"] for series in plot["series"]} == {"综管科", "服务科"}
        for plot in plots
    )
    verification_ok = any(
        plot["plot_type"] == "BarChart" and plot.get("direction") == "col" and plot["grouping"] in ("clustered", None)
        and {series["label"] for series in plot["series"]} == {"核验数量"}
        for plot in plots
    )
    layout_ok = stack_ok and verification_ok
    # Mechanical legality is intentionally weaker than semantic correctness.
    mechanically_valid = references_resolved and references_have_data and actual_count > 0
    semantically_valid = not semantic_errors and set(seen) == set(expected_values)
    return {
        "mechanically_valid": mechanically_valid,
        "reference_syntax_valid": references_resolved,
        "reference_data_present": references_have_data,
        "source_bound": source_bound and set(seen) == set(expected_values),
        "source_errors": source_errors,
        "semantically_valid": semantically_valid,
        "layout_valid": layout_ok,
        "expected_series": list(expected_values),
        "observed_series": list(seen),
        "actual_categories": actual_categories,
        "grouping_summary": grouping_summary,
        "series_checks": series_checks,
        "errors": semantic_errors,
    }


def _is_exact_source_ref(formula: str | None, expected_column: str, first_row: int, last_row: int) -> bool:
    if not formula:
        return False
    match = REF_RE.fullmatch(formula)
    if not match:
        return False
    sheet = (match.group(1) or match.group(2)).replace("''", "'")
    start_col, start_row, end_col, end_row = match.group(3), int(match.group(4)), match.group(5), match.group(6)
    return sheet == "Sheet1" and start_col == expected_column and start_row == first_row and end_col == expected_column and int(end_row or start_row) == last_row


def _layout_valid(inventory):
    for chart in inventory:
        plots = chart["plots"]
        stack_ok = any(
            plot["plot_type"] == "BarChart" and plot.get("direction") == "col" and plot["grouping"] == "stacked"
            and {series["label"] for series in plot["series"]} == {"综管科", "服务科"}
            for plot in plots
        )
        verification_ok = any(
            plot["plot_type"] == "BarChart" and plot.get("direction") == "col" and plot["grouping"] in ("clustered", None)
            and {series["label"] for series in plot["series"]} == {"核验数量"}
            for plot in plots
        )
        if stack_ok and verification_ok:
            return True
    return False


def audit_workbook(path: Path, source_path: Path = SOURCE):
    source = load_workbook(source_path, data_only=False)
    try:
        candidate = load_workbook(path, data_only=False)
    except Exception as exc:
        return {"path": str(path), "format_status": "unreadable", "error": f"{type(exc).__name__}: {exc}", "overall": "unknown"}
    if "Sheet1" not in candidate.sheetnames:
        return {"path": str(path), "format_status": "opened", "overall": "unknown", "reason": "missing expected worksheet Sheet1"}
    changed = source_region_diff(source, candidate)
    inventory = chart_inventory(candidate)
    n_charts = sum(len(x["plots"]) for x in inventory)
    if n_charts == 0:
        return {"path": str(path), "format_status": "opened", "source_intact": not changed, "changed_cells": changed,
                "chart_count": 0, "charts": inventory, "mechanical": "missing", "semantic": "missing", "layout": "missing", "overall": "missing"}
    cats, values, totals = _expected(source)
    flattened = [plot for chart in inventory for plot in chart["plots"]]
    result = _series_audit(candidate, flattened, cats, values, totals)
    layout_ok = _layout_valid(inventory)
    total_check = all(type(a) in (int, float) and type(b) in (int, float) and a + b == c for a, b, c in zip(values["综管科"], values["服务科"], totals))
    overall = "correct" if result["mechanically_valid"] and result["source_bound"] and result["semantically_valid"] and layout_ok and total_check and not changed else (
        "wrong" if result["reference_syntax_valid"] else "unknown"
    )
    return {
        "path": str(path), "format_status": "opened", "source_intact": not changed, "changed_cells": changed,
        "chart_count": len(inventory), "plot_count": n_charts, "charts": inventory,
        "reference_syntax": "correct" if result["reference_syntax_valid"] else "unknown",
        "reference_data": "correct" if result["reference_data_present"] else ("wrong" if result["reference_syntax_valid"] else "unknown"),
        "mechanical": "correct" if result["mechanically_valid"] else ("wrong" if result["reference_syntax_valid"] else "unknown"),
        "source_bound": "correct" if result["source_bound"] else ("wrong" if result["reference_syntax_valid"] else "unknown"),
        "semantic": "correct" if result["semantically_valid"] else ("wrong" if result["reference_syntax_valid"] else "unknown"),
        "layout": "correct" if layout_ok else ("wrong" if result["reference_syntax_valid"] else "unknown"),
        "total_crosscheck": total_check,
        "overall": overall,
        "semantic_audit": result,
    }


def _series_chart(ws, labels, cols, grouping):
    chart = BarChart()
    chart.type = "col"
    chart.grouping = grouping
    chart.overlap = 100 if grouping == "stacked" else 0
    chart.add_data(Reference(ws, min_col=cols[0], max_col=cols[-1], min_row=2, max_row=7), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=8, min_row=3, max_row=7))
    return chart


def write_controls():
    control_dir = OUT / "controls"
    control_dir.mkdir(parents=True, exist_ok=True)
    seed = control_dir / "positive.xlsx"
    shutil.copy2(SOURCE, seed)
    wb = load_workbook(seed)
    ws = wb["Sheet1"]
    stacked = _series_chart(ws, ["综管科", "服务科"], [9, 10], "stacked")
    verification = _series_chart(ws, ["核验数量"], [12], "clustered")
    stacked += verification
    ws.add_chart(stacked, "O2")
    wb.save(seed)

    swap = control_dir / "swapped-legal-series.xlsx"
    shutil.copy2(seed, swap)
    wb = load_workbook(swap)
    chart = wb["Sheet1"]._charts[0]
    # Keep valid local references but exchange the registered/service and verification data columns.
    refs = []
    for plot in chart_plots(chart):
        for series in getattr(plot, "ser", []):
            label, _ = series_label(wb, series)
            ref = formula_of(series.val, ("numRef", "strRef"))
            refs.append((label, ref, series))
    reg = next((x for x in refs if x[0] == "综管科"), None)
    verified = next((x for x in refs if x[0] == "核验数量"), None)
    if reg and verified:
        reg[2].val.numRef.f, verified[2].val.numRef.f = verified[1], reg[1]
    wb.save(swap)

    bad_category = control_dir / "wrong-category.xlsx"
    shutil.copy2(seed, bad_category)
    wb = load_workbook(bad_category)
    ser = wb["Sheet1"]._charts[0].ser[0]
    ser.cat.numRef.f = "Sheet1!$H$2:$H$6"
    wb.save(bad_category)

    bad_value = control_dir / "wrong-value.xlsx"
    shutil.copy2(seed, bad_value)
    wb = load_workbook(bad_value)
    wb["Sheet1"]["J3"] = wb["Sheet1"]["J3"].value + 1
    wb.save(bad_value)

    bad_ref = control_dir / "broken-reference.xlsx"
    shutil.copy2(seed, bad_ref)
    wb = load_workbook(bad_ref)
    wb["Sheet1"]._charts[0].ser[0].val.numRef.f = "Sheet1!$Z$3:$Z$7"
    wb.save(bad_ref)

    missing_sheet = control_dir / "missing-sheet-reference.xlsx"
    shutil.copy2(seed, missing_sheet)
    wb = load_workbook(missing_sheet)
    wb["Sheet1"]._charts[0].ser[0].val.numRef.f = "NoSuchSheet!$A$1:$A$5"
    wb.save(missing_sheet)
    return [seed, swap, bad_category, bad_value, bad_ref, missing_sheet]


def _find_deliveries():
    rows = []
    for root_rel in DELIVERY_ROOTS:
        root = ROOT / root_rel / TASK_ID / "delivery"
        files = sorted(x for x in root.iterdir() if x.is_file()) if root.exists() else []
        if not files:
            rows.append({"pool": root_rel, "status": "no_delivery"})
            continue
        for path in files:
            rows.append({"pool": root_rel, "path": str(path.relative_to(ROOT)), "extension": path.suffix.lower(),
                         "bytes": path.stat().st_size, "sha256": sha256(path), "status": "found"})
    return rows


def check_prior_checker_coverage():
    outcomes = []
    for task_id in ("officeval_086", "officeval_094", "officeval_098", "officeval_100"):
        for name, verifier in (("CS01_finance_089", verify_finance_cs01), ("CS01_survey_097_099", verify_survey_cs01)):
            try:
                verifier(task_id, Path("unused-input"), Path("unused-delivery"))
                status, detail = "accepted", None
            except Exception as exc:
                status, detail = "rejected_before_file_access", f"{type(exc).__name__}: {exc}"
            outcomes.append({"task_id": task_id, "verifier": name, "status": status, "detail": detail})
    return outcomes


def scan_pptx_package(path: Path):
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            chart_parts = sorted(name for name in names if re.fullmatch(r"ppt/charts/chart\d+\.xml", name))
            embedded = sorted(name for name in names if name.startswith("ppt/embeddings/") and name.lower().endswith(".xlsx"))
            chart_details = []
            source_wb = load_workbook(SOURCE, data_only=False)
            expected_categories, expected_values, _ = _expected(source_wb)
            for name in chart_parts:
                root = ElementTree.fromstring(archive.read(name))
                local_names = [item.tag.rsplit("}", 1)[-1] for item in root.iter()]
                rel_name = posixpath.join(posixpath.dirname(name), "_rels", posixpath.basename(name) + ".rels")
                embedded_targets = []
                if rel_name in names:
                    rel_root = ElementTree.fromstring(archive.read(rel_name))
                    for relationship in rel_root:
                        if relationship.attrib.get("Type", "").endswith("/package"):
                            embedded_targets.append(posixpath.normpath(posixpath.join(posixpath.dirname(name), relationship.attrib["Target"])))
                embedded_path = next((target for target in embedded_targets if target in names and target.lower().endswith(".xlsx")), None)
                embedded_wb = None
                embedded_hash = None
                if embedded_path:
                    embedded_bytes = archive.read(embedded_path)
                    embedded_hash = hashlib.sha256(embedded_bytes).hexdigest()
                    try:
                        embedded_wb = load_workbook(BytesIO(embedded_bytes), data_only=False)
                    except Exception:
                        embedded_wb = None
                ns = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
                plot_area = root.find(".//c:plotArea", ns)
                plot_details = []
                expected_seen = set()
                cached_data_matches = True
                content_data_matches = True
                if plot_area is not None:
                    for plot in list(plot_area):
                        plot_name = plot.tag.rsplit("}", 1)[-1]
                        if not plot_name.endswith("Chart"):
                            continue
                        grouping_node = plot.find("c:grouping", ns)
                        direction_node = plot.find("c:barDir", ns)
                        grouping = grouping_node.attrib.get("val") if grouping_node is not None else None
                        direction = direction_node.attrib.get("val") if direction_node is not None else None
                        series_details = []
                        for ser in plot.findall("c:ser", ns):
                            def ref_and_cache(parent_name):
                                parent = ser.find(f"c:{parent_name}", ns)
                                if parent is None:
                                    return None, []
                                formula_node = parent.find(".//c:f", ns)
                                ref = formula_node.text if formula_node is not None else None
                                cache_values = [node.text for node in parent.findall(".//c:pt/c:v", ns)]
                                return ref, cache_values

                            label_ref, label_cache = ref_and_cache("tx")
                            cat_ref, cat_cache = ref_and_cache("cat")
                            value_ref, value_cache = ref_and_cache("val")
                            label = label_cache[0] if label_cache else None
                            try:
                                if embedded_wb is not None:
                                    if label_ref:
                                        label_values = cell_vector(embedded_wb, label_ref)
                                        label = str(label_values[0]) if label_values else label
                                    cats = cell_vector(embedded_wb, cat_ref)
                                    values = cell_vector(embedded_wb, value_ref)
                                else:
                                    cats, values = cat_cache, value_cache
                            except (ValueError, TypeError, KeyError):
                                cats, values = cat_cache, value_cache
                            expected_for_label = expected_values.get(label)
                            row_content_match = label in expected_values and cats == expected_categories and values == expected_for_label
                            if label in expected_values:
                                expected_seen.add(label)
                            if not row_content_match:
                                content_data_matches = False
                            if embedded_wb is not None and label_ref:
                                cached_data_matches = cached_data_matches and label_cache[:1] == [str(cell_vector(embedded_wb, label_ref)[0])]
                            cached_data_matches = cached_data_matches and [str(x) for x in cats] == [str(x) for x in cat_cache] and [str(x) for x in values] == [str(x) for x in value_cache]
                            series_details.append({
                                "label": label, "label_ref": label_ref, "label_cache": label_cache,
                                "category_ref": cat_ref, "category_cache": cat_cache,
                                "value_ref": value_ref, "value_cache": value_cache,
                                "embedded_categories": cats, "embedded_values": values,
                                "content_matches_frozen_source_by_value": row_content_match,
                            })
                        plot_details.append({"plot_type": plot_name, "direction": direction, "grouping": grouping, "series": series_details})
                pptx_layout_match = any(
                    p["plot_type"] == "barChart" and p["direction"] == "col" and p["grouping"] == "stacked"
                    and {s["label"] for s in p["series"]} == {"综管科", "服务科"} for p in plot_details
                ) and any(
                    p["plot_type"] == "barChart" and p["direction"] == "col" and p["grouping"] == "clustered"
                    and {s["label"] for s in p["series"]} == {"核验数量"} for p in plot_details
                )
                chart_details.append({
                    "part": name,
                    "chart_types": sorted({x for x in local_names if x in {"barChart", "lineChart", "pieChart", "scatterChart", "areaChart", "doughnutChart"}}),
                    "series_count": local_names.count("ser"),
                    "plots": plot_details,
                    "embedded_workbook_part": embedded_path,
                    "embedded_workbook_sha256": embedded_hash,
                    "embedded_content_matches_frozen_source_by_value": content_data_matches and expected_seen == set(expected_values),
                    "chart_cache_matches_embedded_workbook": cached_data_matches if embedded_wb is not None else None,
                    "direct_source_trace": False,
                    "layout_matches_input_example_contract": bool(pptx_layout_match),
                })
            return {
                "zip_readable": True,
                "chart_part_count": len(chart_parts),
                "embedded_xlsx_count": len(embedded),
                "chart_parts": chart_details,
                "status": "native_chart_parts_and_embedded_data_inspected; renderer_not_checked" if chart_parts else "no_standard_chart_parts_shapes_not_assessed",
            }
    except Exception as exc:
        return {"zip_readable": False, "status": "unknown", "error": f"{type(exc).__name__}: {exc}"}


def _summary(records):
    paths = [x for x in records if x.get("status") == "found"]
    xlsx = [x for x in paths if x["extension"] == ".xlsx"]
    unique = {}
    for item in paths:
        unique.setdefault(item["sha256"], item)
    audit = [x for x in paths if "audit" in x]
    unique_xlsx = {}
    for item in audit:
        if item["extension"] == ".xlsx":
            unique_xlsx.setdefault(item["sha256"], item)
    pptx = [x for x in paths if x["extension"] == ".pptx"]
    pptx_chart_parts = [chart for item in pptx for chart in item.get("package_scan", {}).get("chart_parts", [])]
    return {
        "pool_paths": len(paths),
        "no_delivery_roots": sum(x["status"] == "no_delivery" for x in records),
        "non_xlsx_paths": len(paths) - len(xlsx),
        "xlsx_paths": len(xlsx),
        "unique_byte_artifacts": len(unique),
        "unique_xlsx_artifacts": len({x["sha256"] for x in xlsx}),
        "path_audit_counts": _counts(audit),
        "unique_xlsx_audit_counts": _counts(list(unique_xlsx.values())),
        "pptx_paths": len(pptx),
        "pptx_unique_byte_artifacts": len({x["sha256"] for x in pptx}),
        "pptx_native_chart_parts": sum(x.get("package_scan", {}).get("chart_part_count", 0) for x in pptx),
        "pptx_chart_parts_matching_frozen_values": sum(x.get("embedded_content_matches_frozen_source_by_value", False) for x in pptx_chart_parts),
        "pptx_chart_parts_matching_layout_contract": sum(x.get("layout_matches_input_example_contract", False) for x in pptx_chart_parts),
        "pptx_chart_parts_direct_source_traces": sum(x.get("direct_source_trace", False) for x in pptx_chart_parts),
        "pptx_chart_caches_matching_embedded_workbook": sum(x.get("chart_cache_matches_embedded_workbook", False) for x in pptx_chart_parts),
    }


def _counts(rows):
    out = {key: 0 for key in ("correct", "wrong", "unknown", "missing", "not_auditable")}
    for row in rows:
        status = row.get("audit", {}).get("overall", row.get("overall", "not_auditable"))
        out[status if status in out else "unknown"] += 1
    return out


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    original_wb = load_workbook(SOURCE, data_only=False)
    inventory = []
    for ws in original_wb.worksheets:
        inventory.append({"sheet": ws.title, "max_row": ws.max_row, "max_column": ws.max_column,
                          "nonempty_cells": [{"cell": c.coordinate, "value": c.value} for row in ws.iter_rows() for c in row if c.value is not None]})
    records = _find_deliveries()
    for row in records:
        if row["status"] != "found":
            continue
        if row["extension"] == ".xlsx":
            row["audit"] = audit_workbook(ROOT / row["path"])
        elif row["extension"] == ".pptx":
            row["package_scan"] = scan_pptx_package(ROOT / row["path"])
            row["audit"] = {"overall": "not_auditable", "reason": "PPTX is outside the XLSX-specific binding checker; see package scan"}
        else:
            row["audit"] = {"overall": "not_auditable", "reason": "unsupported delivery container"}
    controls = []
    for path in write_controls():
        outcome = audit_workbook(path)
        controls.append({"path": str(path.relative_to(ROOT)), **outcome})
    report = {
        "experiment": "CS05",
        "task_id": TASK_ID,
        "protocol": "docs/evidence/DEMO2-CS05-PROTOCOL-20261125.md",
        "evidence_markdown": "docs/evidence/DEMO2-CS05-RESULTS-20261125.md",
        "disclaimer": "No rubric, grader, score, model or paid API was used. This is not an OfficeVal score or author test.",
        "source": {"path": str(SOURCE.relative_to(ROOT)), "sha256": sha256(SOURCE), "sheets": inventory},
        "prior_cs_verifier_coverage": check_prior_checker_coverage(),
        "candidate_screen": [
            {"task_id": "086", "format": "xlsx+png", "has_xlsx_source_and_chart_request": True, "explicitly_editable": True, "output_container_specified": True, "target": "original workbook Sheet2"},
            {"task_id": "094", "format": "xlsx+png", "has_xlsx_source_and_chart_request": True, "explicitly_editable": False, "output_container_specified": False},
            {"task_id": "098", "format": "xlsx", "has_xlsx_source_and_chart_request": True, "explicitly_editable": False, "output_container_specified": False},
            {"task_id": "100", "format": "xlsx+png", "has_xlsx_source_and_chart_request": True, "explicitly_editable": True, "output_container_specified": False, "selected": True},
            {"task_id": "066", "format": "pptx+xlsx", "has_xlsx_source_and_chart_request": False, "eligible": False, "reason": "chart target is a PPT slide"},
            {"task_id": "084", "format": "xlsx+png", "has_xlsx_source_and_chart_request": False, "eligible": False, "reason": "macro print button, not a data chart"},
            {"task_id": "088", "format": "xlsx+docx", "has_xlsx_source_and_chart_request": False, "eligible": False, "reason": "image embedding and document formatting, not a data chart"},
            {"task_id": "096", "format": "jpg only", "eligible": False},
            {"task_id": "093", "format": "xlsx+png", "eligible": False, "reason": "editable shape, not data chart"},
            {"task_ids": ["089", "097", "099"], "eligible": False, "reason": "excluded CS01/02 questions"},
        ],
        "mapping": {"status": "conditional interpretation from instruction, source workbook and example image; not a unique format constraint", "categories": "Sheet1!H3:H7", "registered_admin": "Sheet1!I3:I7", "registered_service": "Sheet1!J3:J7", "registered_total_crosscheck_only": "Sheet1!K3:K7", "verified": "Sheet1!L3:L7"},
        "historical_deliveries": records,
        "summary": _summary(records),
        "controls": controls,
    }
    (OUT / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "source-inventory.json").write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# CS-05：独立外推验证结果",
        "",
        "## 范围",
        "按预注册 instruction + 文件格式筛选，排除 CS-01/02 的 089/097/099。四题表示有 XLSX 源 + 数据图表需求；并非全部明确要求原生 Excel 输出。主实验固定为 100；它历史上跑过，并非全新 OfficeVal 题，本次只验证 CS 图表绑定规则是否能迁移。本报告未读 rubric/评分器，不调用 API，不测作者，不生成官方得分。",
        "",
        "## 候选清点",
        "四个符合‘XLSX 源 + 数据图表需求’的题：086、094、098、100。086 明确要求在原工作簿 Sheet2 完成且可编辑；100 明确要求可编辑但没有指定输出容器；094/098 输出格式及可编辑未说明。066 虽有 XLSX 输入，但目标是 PPT 折线图；084 是宏按钮/打印预览；088 是图片嵌入；093 是可编辑图形而非数据图；096 仅 JPG。均按图表意图或输入条件排除。四题图型异质；100 按预登记规则作为唯一主样本，其余不并入分母。",
        "原 CS-01 两个未改专项 verifier 对四题均在读文件前拒绝，既有零样本覆盖为 0/4。本轮为 100 新写局部绑定检查与受控测试，属于方法迁移后的实现适配，不是原检查器直接泛化；逐题 guard 回执见 `results.json`。",
        "",
        "## 原件映射",
        "题 100 的原始 XLSX 在 Sheet1 使用 H3:H7 类别、I3:I7 综管科、J3:J7 服务科、K3:K7 合计、L3:L7 核验数量。结合 instruction 示例，当前审计采用 I/J 堆叠与 L 并列、K 作 I+J 校验的条件映射；题意未明确输入 Sheet/列/输出容器，故这不是唯一官方解释。哈希和逐格原始内容见 `results.json` 与 `source-inventory.json`。",
        "",
        "## 历史交件自然覆盖率",
        f"冻结历史池有 {report['summary']['pool_paths']} 个交付路径：XLSX {report['summary']['xlsx_paths']}、PPTX {report['summary']['non_xlsx_paths']}；六个预设根无交付。路径分母判据计数：{json.dumps(report['summary']['path_audit_counts'], ensure_ascii=False)}。XLSX 唯一字节数={report['summary']['unique_xlsx_artifacts']}，去重判据计数={json.dumps(report['summary']['unique_xlsx_audit_counts'], ensure_ascii=False)}。PPTX 路径/唯一字节={report['summary']['pptx_paths']}/{report['summary']['pptx_unique_byte_artifacts']}，原生 chart parts={report['summary']['pptx_native_chart_parts']}，其中缓存与嵌入工作簿一致={report['summary']['pptx_chart_caches_matching_embedded_workbook']}、嵌入值匹配原件={report['summary']['pptx_chart_parts_matching_frozen_values']}、布局符合条件示例={report['summary']['pptx_chart_parts_matching_layout_contract']}、直接源格链路={report['summary']['pptx_chart_parts_direct_source_traces']}。PPTX 是 OOXML/嵌入数据部分审计，不归入 XLSX 检查器判分。",
        "",
        "逐路径、哈希、格式、是否可审、逐图引用和原因记录于 `results.json`。机械引用有效性、是否直接引用冻结源格、题意语义映射、布局和源区保护分别记录；合法单元格引用不等于源追溯，更不等于图表达正确。",
        "",
        "## 受控对照",
        "",
        "| 变体 | 预期 | 实测 |",
        "|---|---|---|",
    ]
    expected = {"positive.xlsx": "全层通过", "swapped-legal-series.xlsx": "引用/源格机械有效但系列语义错误", "wrong-category.xlsx": "引用/数据有效但类别不符", "wrong-value.xlsx": "源区变异/源区保护失败", "broken-reference.xlsx": "引用语法可解析但数据为空，机械层拒绝", "missing-sheet-reference.xlsx": "工作表不存在，引用语法/解析未知"}
    for control in controls:
        lines.append(f"| `{Path(control['path']).name}` | {expected[Path(control['path']).name]} | overall={control.get('overall')}; syntax={control.get('reference_syntax')}; data={control.get('reference_data')}; source_bound={control.get('source_bound')}; semantic={control.get('semantic')}; layout={control.get('layout')}; source_intact={control.get('source_intact')} |")
    lines += [
        "",
        "正对照仅证明本地构造的三列绑定与结构合同能被读取；它不证明视觉布局质量或整题完成。若反例仍被判 `correct`，检测器即被证伪。逐例单元格引用见 `results.json`。",
        "",
        "## 结论边界",
        "本轮只覆盖题 100 的固定源矩阵与既存历史文件。PPTX package chart parts 与嵌入数据可读，数值与原件相符，但没有直连原件源格且图表分组不符合示例条件；未验证 PowerPoint 实际渲染。无 chart part 也不证明全由图片构成。检测通过也不表示图表美观、读者可理解、官方 rubric 得分、任务正确或可迁移到 086/094/098。无法解析项留在分母；不可审文件没有被算作成功。",
        "",
        "复现：`python scripts/experiments/officeval_cs05_binding.py`；定向测试：`python -m pytest -q tests/test_officeval_cs05_binding.py`。",
    ]
    per_file_rows = []
    for row in records:
        if row["status"] != "found":
            continue
        short_hash = row["sha256"][:12]
        if row["extension"] == ".xlsx":
            audit = row["audit"]
            check = audit.get("semantic_audit", {})
            checks = check.get("series_checks", [])
            matched = sum(x.get("values_match_frozen_source", False) and x.get("categories_match_frozen_source", False) for x in checks)
            expected_count = sum(x.get("status") == "expected_series" for x in checks)
            extra_totals = sum(x.get("values_match_frozen_total", False) for x in checks)
            facts = f"source intact={audit.get('source_intact')}; expected series values match={matched}/{expected_count}; matching total series={extra_totals}; labels={','.join(x.get('label') or '?' for x in checks)}"
            per_file_rows.append(f"| `{Path(row['pool']).name}` | XLSX / `{short_hash}` | {audit.get('chart_count', 0)} | {audit.get('mechanical')} / {audit.get('source_bound')} / {audit.get('semantic')} / {audit.get('layout')} | {facts} |")
        elif row["extension"] == ".pptx":
            scan = row.get("package_scan", {})
            charts = scan.get("chart_parts", [])
            chart_facts = []
            for chart in charts:
                series = [item for plot in chart.get("plots", []) for item in plot.get("series", [])]
                matched = sum(x.get("content_matches_frozen_source_by_value", False) for x in series)
                chart_facts.append(f"native chart; embedded values={matched}/{len(series)}; cache/embed={chart.get('chart_cache_matches_embedded_workbook')}; direct source trace={chart.get('direct_source_trace')}; example layout={chart.get('layout_matches_input_example_contract')}")
            per_file_rows.append(f"| `{Path(row['pool']).name}` | PPTX / `{short_hash}` | {scan.get('chart_part_count', 0)} part | not scored by XLSX checker | {'; '.join(chart_facts) or scan.get('status')} |")
    per_file_section = [
        "## 逐件历史交付",
        "",
        "| 历史路线 | 格式 / SHA256 前 12 位 | 原生图数 | 机械 / 直绑源格 / 语义 / 布局 | 可审计事实 |",
        "|---|---|---:|---|---|",
        *per_file_rows,
        "",
        "五个 XLSX 历史路径哈希相同，代表 1 个唯一文件；其源表数据未变，三个预期数值系列和类别值均与原件相符，但图表连到同一交件中的辅助副本而非原件源格，并把‘合计’作为第四个堆叠系列。故“内容与源数值相同”与“有直接来源链”分开，按预注册条件布局不通过。两份 PPTX 哈希相同，包内各有标准 chart part 与嵌入工作簿；三个系列的缓存/嵌入数值与原件相符，但全放在一个 stacked 组、无原件直接引用。本轮能证实原生图表部件及嵌入数值，不判视觉渲染或官方任务成败。",
    ]
    lines[lines.index("## 受控对照"):lines.index("## 受控对照")] = per_file_section + [""]
    markdown = "\n".join(lines) + "\n"
    (OUT / "results.md").write_text(markdown, encoding="utf-8")
    EVIDENCE.write_text(markdown, encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    for c in controls:
        print(Path(c["path"]).name, c.get("overall"), c.get("mechanical"), c.get("semantic"), c.get("layout"), c.get("source_intact"))


if __name__ == "__main__":
    run()
