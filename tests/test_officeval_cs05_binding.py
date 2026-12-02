from zipfile import ZipFile

from openpyxl import Workbook, load_workbook

from scripts.experiments.officeval_cs05_binding import audit_workbook, check_prior_checker_coverage, scan_pptx_package
from scripts.experiments.officeval_cs05_binding import _series_chart


def _seed(path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"
    sheet.append([])
    sheet.append(["", "", "", "", "", "", "", "资源类别", "综管科", "服务科", "合计", "核验数量"])
    for row in [
        [None] * 7 + ["便携学习终端", 6, 9, 15, 13],
        [None] * 7 + ["智能显示设备", 22, 8, 30, 27],
        [None] * 7 + ["网络接入设备", 18, 6, 24, 22],
        [None] * 7 + ["多功能文印设备", 12, 3, 15, 14],
        [None] * 7 + ["移动采集设备", 5, 2, 7, 6],
    ]:
        sheet.append(row)
    workbook.save(path)


def _add_combo_chart(path):
    workbook = load_workbook(path)
    sheet = workbook["Sheet1"]
    stacked = _series_chart(sheet, ["综管科", "服务科"], [9, 10], "stacked")
    verification = _series_chart(sheet, ["核验数量"], [12], "clustered")
    stacked += verification
    sheet.add_chart(stacked, "O2")
    workbook.save(path)


def test_blank_delivery_is_missing_and_correct_combo_chart_passes(tmp_path):
    source = tmp_path / "source.xlsx"
    candidate = tmp_path / "candidate.xlsx"
    _seed(source)
    _seed(candidate)
    missing = audit_workbook(candidate, source)
    assert missing["overall"] == "missing"

    _add_combo_chart(candidate)
    correct = audit_workbook(candidate, source)
    assert correct["mechanical"] == "correct"
    assert correct["reference_syntax"] == "correct"
    assert correct["reference_data"] == "correct"
    assert correct["source_bound"] == "correct"
    assert correct["semantic"] == "correct"
    assert correct["layout"] == "correct"
    assert correct["overall"] == "correct"


def test_valid_references_do_not_hide_series_swap_or_source_mutation(tmp_path):
    source = tmp_path / "source.xlsx"
    candidate = tmp_path / "candidate.xlsx"
    _seed(source)
    _seed(candidate)
    _add_combo_chart(candidate)

    workbook = load_workbook(candidate)
    chart = workbook["Sheet1"]._charts[0]
    plots = chart._charts or [chart]
    admin = next(series for plot in plots for series in getattr(plot, "ser", []) if series.val.numRef.f.endswith("$I$3:$I$7"))
    verified = next(series for plot in plots for series in getattr(plot, "ser", []) if series.val.numRef.f.endswith("$L$3:$L$7"))
    admin.val.numRef.f, verified.val.numRef.f = verified.val.numRef.f, admin.val.numRef.f
    workbook.save(candidate)
    swapped = audit_workbook(candidate, source)
    assert swapped["mechanical"] == "correct"
    assert swapped["reference_syntax"] == "correct"
    assert swapped["source_bound"] == "wrong"
    assert swapped["semantic"] == "wrong"
    assert swapped["overall"] == "wrong"

    _seed(candidate)
    _add_combo_chart(candidate)
    workbook = load_workbook(candidate)
    workbook["Sheet1"]["J3"] = 10
    workbook.save(candidate)
    mutated = audit_workbook(candidate, source)
    assert mutated["source_intact"] is False
    assert mutated["overall"] == "wrong"


def test_wrong_category_and_broken_reference_do_not_pass(tmp_path):
    source = tmp_path / "source.xlsx"
    candidate = tmp_path / "candidate.xlsx"
    _seed(source)
    _seed(candidate)
    _add_combo_chart(candidate)
    workbook = load_workbook(candidate)
    workbook["Sheet1"]._charts[0].ser[0].cat.numRef.f = "Sheet1!$H$2:$H$6"
    workbook.save(candidate)
    wrong_category = audit_workbook(candidate, source)
    assert wrong_category["mechanical"] == "correct"
    assert wrong_category["reference_data"] == "correct"
    assert wrong_category["semantic"] == "wrong"
    assert wrong_category["overall"] == "wrong"

    workbook = load_workbook(candidate)
    workbook["Sheet1"]._charts[0].ser[0].val.numRef.f = "Sheet1!$Z$3:$Z$7"
    workbook.save(candidate)
    empty_data = audit_workbook(candidate, source)
    assert empty_data["reference_syntax"] == "correct"
    assert empty_data["reference_data"] == "wrong"
    assert empty_data["mechanical"] == "wrong"
    assert empty_data["overall"] == "wrong"

    workbook = load_workbook(candidate)
    workbook["Sheet1"]._charts[0].ser[0].val.numRef.f = "NoSuchSheet!$A$1:$A$5"
    workbook.save(candidate)
    missing_sheet = audit_workbook(candidate, source)
    assert missing_sheet["reference_syntax"] == "unknown"
    assert missing_sheet["mechanical"] == "unknown"
    assert missing_sheet["overall"] == "unknown"


def test_matching_values_copied_elsewhere_are_not_source_trace_and_separate_charts_are_not_one_combo(tmp_path):
    source = tmp_path / "source.xlsx"
    candidate = tmp_path / "candidate.xlsx"
    _seed(source)
    _seed(candidate)
    _add_combo_chart(candidate)
    workbook = load_workbook(candidate)
    sheet = workbook["Sheet1"]
    sheet["P2"] = "资源类别"
    sheet["Q2"] = "综管科"
    sheet["R2"] = "服务科"
    sheet["S2"] = "核验数量"
    for row in range(3, 8):
        sheet[f"P{row}"] = sheet[f"H{row}"].value
        sheet[f"Q{row}"] = sheet[f"I{row}"].value
        sheet[f"R{row}"] = sheet[f"J{row}"].value
        sheet[f"S{row}"] = sheet[f"L{row}"].value
    for plot in sheet._charts[0]._charts:
        for series in plot.ser:
            label = series.tx.strRef.f
            col = {"'Sheet1'!I2": "Q", "'Sheet1'!J2": "R", "'Sheet1'!L2": "S"}[label]
            series.val.numRef.f = f"Sheet1!${col}$3:${col}$7"
            series.cat.numRef.f = "Sheet1!$P$3:$P$7"
    workbook.save(candidate)
    copied_values = audit_workbook(candidate, source)
    assert copied_values["mechanical"] == "correct"
    assert copied_values["semantic"] == "correct"
    assert copied_values["source_bound"] == "wrong"
    assert copied_values["overall"] == "wrong"

    _seed(candidate)
    workbook = load_workbook(candidate)
    sheet = workbook["Sheet1"]
    stacked = _series_chart(sheet, ["综管科", "服务科"], [9, 10], "stacked")
    verification = _series_chart(sheet, ["核验数量"], [12], "clustered")
    sheet.add_chart(stacked, "O2")
    sheet.add_chart(verification, "O20")
    workbook.save(candidate)
    split = audit_workbook(candidate, source)
    assert split["source_bound"] == "correct"
    assert split["semantic"] == "correct"
    assert split["layout"] == "wrong"
    assert split["overall"] == "wrong"


def test_pptx_standard_chart_parts_are_distinguished_from_shapes(tmp_path):
    package = tmp_path / "chart.pptx"
    with ZipFile(package, "w") as archive:
        archive.writestr(
            "ppt/charts/chart1.xml",
            '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            '<c:chart><c:plotArea><c:barChart><c:ser/><c:ser/></c:barChart></c:plotArea></c:chart></c:chartSpace>',
        )
        archive.writestr("ppt/embeddings/Microsoft_Excel_Worksheet1.xlsx", b"fixture")
    scan = scan_pptx_package(package)
    assert scan["status"] == "native_chart_parts_and_embedded_data_inspected; renderer_not_checked"
    assert scan["chart_part_count"] == 1
    assert scan["embedded_xlsx_count"] == 1

    shapes = tmp_path / "shapes.pptx"
    with ZipFile(shapes, "w") as archive:
        archive.writestr("ppt/slides/slide1.xml", "<p:sld xmlns:p='urn:test'/>")
    shape_scan = scan_pptx_package(shapes)
    assert shape_scan["status"] == "no_standard_chart_parts_shapes_not_assessed"


def test_unmodified_cs01_verifiers_reject_all_four_new_candidates_before_file_access():
    outcomes = check_prior_checker_coverage()
    assert len(outcomes) == 8
    assert {x["task_id"] for x in outcomes} == {
        "officeval_086", "officeval_094", "officeval_098", "officeval_100"
    }
    assert all(x["status"] == "rejected_before_file_access" for x in outcomes)
