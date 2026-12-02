from zipfile import ZipFile

import pytest

from scripts.experiments.officeval_rg_office import W, evaluate


def test_ref_image_obligations_distinguish_explicit_contradiction_from_inheritance(tmp_path):
    inputs, out = tmp_path / "source", tmp_path / "delivery"
    inputs.mkdir()
    out.mkdir()
    name = "毕业实习报告.docx"
    with ZipFile(out / name, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{W[1:-1]}"><w:body>'
                   '<w:p><w:pPr><w:jc w:val="left"/></w:pPr><w:r><w:t>实习单位：A</w:t></w:r></w:p>'
                   '<w:p><w:r><w:t>实习日期：B</w:t></w:r></w:p></w:body></w:document>')
    rows = evaluate("officeval_004", inputs, out, [dict(name=name, base=name)])
    assert [r["state"] for r in rows] == ["fail", "unknown", "unknown"]


def test_native_chart_is_not_proof_of_source_data(tmp_path):
    ox = pytest.importorskip("openpyxl")
    from openpyxl.chart import Reference, ScatterChart, Series

    source, out = tmp_path / "source", tmp_path / "delivery"
    source.mkdir()
    out.mkdir()
    name = "表1.xlsx"
    wb = ox.Workbook()
    ws = wb.active
    for r in [("frequency", "S11"), (1, -2), (2, -6)]:
        ws.append(r)
    wb.save(source / name)
    c = ScatterChart()
    c.series.append(Series(Reference(ws, min_col=2, min_row=2, max_row=3),
                           Reference(ws, min_col=1, min_row=2, max_row=3)))
    ws.add_chart(c, "E1")
    unit = [dict(name=name, base=name)]
    for v, expected in [(-6, "pass"), (80, "fail")]:
        ws["B3"] = v
        wb.save(out / name)
        rows = evaluate("officeval_085", source, out, unit)
        assert [r["state"] for r in rows] == ["pass", expected, "unknown"]
