from pathlib import Path

import pytest
from openpyxl import load_workbook
from openpyxl.chart import BarChart, PieChart, Reference

from scripts.experiments.officeval_cs_survey import verify


ROOT = Path(__file__).resolve().parents[1] / "outputs/ov-full-data/task_files"


@pytest.mark.parametrize("task,q,start,first,last", [(97,6,2,4,8),(99,4,25,27,30)])
def test_original_challenges(tmp_path, task,q,start,first,last):
    inputs = ROOT / f"officeval_{task:03}"
    if not inputs.exists():
        pytest.skip("requires local public OfficeVal input workbook")
    src = next(inputs.glob("*.xlsx"))
    def run():
        return {x["id"]:x for x in verify(task,inputs,tmp_path)}
    key = f"q{q}_chart"
    assert run()[key]["observed"]["reason"] == "no_delivery"
    book = load_workbook(src)
    sheet = book.active
    book.save(tmp_path/src.name)
    assert run()[key]["state"] == "missing"
    if task == 97:
        assert run()["q22_chart"]["state"] == "unknown"
    for r in range(first,last+1):
        sheet.cell(r,12,int(sheet.cell(r,2).value))
    chart = PieChart()
    chart.add_data(Reference(sheet,min_col=12,min_row=first,max_row=last))
    chart.set_categories(Reference(sheet,min_col=1,min_row=first,max_row=last))
    sheet.add_chart(chart,f"E{start}")
    book.save(tmp_path/src.name)
    assert run()[key]["state"] == "correct"
    chart.anchor = f"B{start}"
    book.save(tmp_path/src.name)
    assert run()[key]["state"] == "wrong"
    chart.anchor = f"E{start}"
    sheet.cell(first,12).value += 1
    book.save(tmp_path/src.name)
    assert run()[key]["state"] == "wrong"
    sheet.cell(first,12).value = "=1+1"
    sheet.cell(first,1).value = "mutated"
    book.save(tmp_path/src.name)
    result = run()
    assert result[key]["state"] == "unknown"
    assert result["source_region"]["observed"]["changed_cells"] == [f"A{first}"]
    assert result["source_region"]["state"] == "wrong"


def test_other_question_data(tmp_path):
    inputs = ROOT / "officeval_097"
    if not inputs.exists():
        pytest.skip("requires local public OfficeVal input workbook")
    src = next(inputs.glob("*.xlsx"))
    book = load_workbook(src)
    sheet = book.active
    chart = BarChart()
    chart.type = "bar"
    for r in range(4,9):
        sheet.cell(r,12,int(sheet.cell(r,2).value))
    chart.add_data(Reference(sheet,min_col=12,min_row=4,max_row=8))
    chart.set_categories(Reference(sheet,min_col=1,min_row=4,max_row=8))
    sheet.add_chart(chart,"E18")
    book.save(tmp_path/src.name)
    facts = {x["id"]:x for x in verify(97,inputs,tmp_path)}
    assert facts["q8_chart"]["observed"]["reason"] == "source_pairs_differ"
    assert facts["q6_chart"]["state"] == "missing"
