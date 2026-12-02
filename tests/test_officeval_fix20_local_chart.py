import shutil
from zipfile import ZipFile

import pytest
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, PieChart
from openpyxl.chart import LineChart

from scripts.experiments.officeval_fix20_local_chart import apply, inspect, verify


def _survey_book(path, task):
    wb = Workbook()
    ws = wb.active
    ws.title = "Survey"
    qs = [1, 6] if task == "officeval_097" else [4, 5]
    row = 1
    for q in qs:
        ws.cell(row, 1, f"第{q}题：问题")
        ws.cell(row + 1, 1, "选项")
        ws.cell(row + 1, 2, "人数")
        ws.cell(row + 1, 3, "比例")
        ws.cell(row + 2, 1, "甲")
        ws.cell(row + 2, 2, 3)
        ws.cell(row + 2, 3, 0.6)
        ws.cell(row + 3, 1, "乙")
        ws.cell(row + 3, 2, 2)
        ws.cell(row + 3, 3, 0.4)
        row += 5
    wb.save(path)


@pytest.mark.parametrize("task,instruction,wanted", [
    ("officeval_097", "make charts", "q1_chart"),
    ("officeval_099", "make charts", "q4_chart"),
])
def test_inspect_apply_verify_selected_requirements_only(tmp_path, task, instruction, wanted):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    source = source_dir / "source.xlsx"
    _survey_book(source, task)
    seed = tmp_path / "seed.xlsx"
    shutil.copyfile(source, seed)
    out = tmp_path / "out.xlsx"

    initial = inspect(task, instruction, source_dir, seed)
    assert next(r for r in initial if r["id"] == wanted)["state"] == "missing"
    # Unknown or already-satisfied IDs are not valid repair authority.
    with pytest.raises(ValueError):
        apply(task, instruction, source_dir, seed, out, ["not-a-requirement"])
    assert apply(task, instruction, source_dir, seed, out, [wanted]) == [wanted]
    assert verify(task, instruction, source_dir, seed, out, [wanted])

    after = inspect(task, instruction, source_dir, out)
    assert next(r for r in after if r["id"] == wanted)["state"] == "met"
    wb = load_workbook(out)
    assert len(wb["Survey"]._charts) == 1
    expected = PieChart if task.endswith("099") or wanted == "q6_chart" else BarChart
    assert isinstance(wb["Survey"]._charts[0], expected)
    # An unsupported drawing changes an unselected requirement to unknown;
    # this must not be treated as progress or pass the verifier.
    with ZipFile(out, "a") as archive:
        archive.writestr("xl/media/uninspected.png", b"synthetic")
    assert not verify(task, instruction, source_dir, seed, out, [wanted])


def test_keeps_existing_correct_chart_and_rejects_nonrepairable_state(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    source = source_dir / "source.xlsx"
    _survey_book(source, "officeval_097")
    seed = tmp_path / "seed.xlsx"
    wb = load_workbook(source)
    ws = wb["Survey"]
    chart = PieChart()
    from openpyxl.chart import Reference
    chart.add_data(Reference(ws, min_col=2, min_row=8, max_row=9))
    chart.set_categories(Reference(ws, min_col=1, min_row=8, max_row=9))
    ws.add_chart(chart, "E6")
    wb.save(seed)
    rows = inspect("officeval_097", "", source_dir, seed)
    assert next(r for r in rows if r["id"] == "q6_chart")["state"] == "met"
    with pytest.raises(ValueError):
        apply("officeval_097", "", source_dir, seed, tmp_path / "out.xlsx", ["q6_chart"])
    out = tmp_path / "out.xlsx"
    apply("officeval_097", "", source_dir, seed, out, ["q1_chart"])
    result = load_workbook(out)
    assert len(result["Survey"]._charts) == 2
    assert next(r for r in inspect("officeval_097", "", source_dir, out)
                if r["id"] == "q6_chart")["state"] == "met"


def test_unknown_task_and_ambiguous_source_fail_closed(tmp_path):
    assert inspect("officeval_100", "", tmp_path, tmp_path / "missing.xlsx") == []
    d = tmp_path / "many"
    d.mkdir()
    _survey_book(d / "a.xlsx", "officeval_097")
    _survey_book(d / "b.xlsx", "officeval_097")
    assert inspect("officeval_097", "", d, d / "a.xlsx") == []


def test_finance_repair_uses_existing_source_audit_and_native_chart(tmp_path):
    source_dir = tmp_path / "finance-source"
    source_dir.mkdir()
    source = source_dir / "finance.xlsx"
    wb = Workbook()
    data = wb.active
    data.title = "Data"
    data.append(["period", "x", "x", "x", "x", "x", "x", "x", "x", "x", "x", "x"])
    data.append([None] * 12)
    data.append(["period", "毛利率", "净利率", "净资产收益率(ROE)", None, None, None,
                 "资产负债率", None, None, "营业收入增长率", "净利润增长率"])
    for i in range(4, 13):
        data.append([f"202{i-4}", i, i + 1, i + 2, None, None, None, i + 3,
                     None, None, i + 4, i + 5])
    wb.create_sheet("Charts")
    wb.save(source)
    seed = tmp_path / "seed-finance.xlsx"
    shutil.copyfile(source, seed)
    out = tmp_path / "repaired-finance.xlsx"

    rows = inspect("officeval_089", "chart", source_dir, seed)
    target = next(r for r in rows if r["id"] == "089-B-line")
    assert target["state"] == "missing" and target["eligible"]
    apply("officeval_089", "chart", source_dir, seed, out, [target["id"]])
    assert verify("officeval_089", "chart", source_dir, seed, out, [target["id"]])
    fixed = load_workbook(out)
    assert isinstance(fixed["Charts"]._charts[0], LineChart)
