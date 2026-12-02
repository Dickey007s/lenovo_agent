from openpyxl import Workbook, load_workbook
from openpyxl.chart import LineChart, Reference, BarChart
import pytest

from scripts.experiments.officeval_cs_audit import SPEC, verify


@pytest.fixture
def fixture(tmp_path):
    initial = tmp_path / "src.xlsx"
    out = tmp_path / "delivered.xlsx"
    book = Workbook()
    source = book.active
    source.title = "source"
    for col, metric, kind in SPEC:
        source[f"{col}3"] = metric
        for i in range(4,13):
            source[f"A{i}"] = f"period-{i}"
            source[f"{col}{i}"] = i*ord(col)/100
    book.save(initial)
    return initial,out


def delivery(fixture, mode):
    initial,out = fixture
    wb = load_workbook(initial)
    src = wb.active
    dst = wb.create_sheet("sheet2")
    for kind in ("line","column"):
        chart = LineChart() if kind=="line" else BarChart()
        for c,metric,k in SPEC:
            if k!=kind:
                continue
            for i in range(3,13):
                data = src[f"{c}{i}"].value
                dst[f"{c}{i}"] = data if mode=="copy" else f"='source'!{c}{i}"
                dst[f"A{i}"] = src[f"A{i}"].value
            if mode=="wrong":
                dst[f"{c}8"] = -999
            if mode=="period":
                dst["A8"] = "different period"
            if mode=="metric":
                for i in range(4,13):
                    dst[f"{c}{i}"] = src[f"H{i}"].value
            if mode=="unknown":
                dst[f"{c}5"] = "=INDIRECT(A1)"
            if mode=="empty_denominator":
                dst[f"{c}4"] = "=IFERROR(U4/S4,0)"
            n=ord(c)-64
            chart.add_data(Reference(dst,min_col=n,min_row=3,max_row=12),titles_from_data=True)
        chart.set_categories(Reference(dst,min_col=1,min_row=4,max_row=12))
        if mode!="missing":
            dst.add_chart(chart,"R1" if kind=="line" else "R20")
    if mode=="tamper":
        src["B8"]=-999
    wb.save(out)
    return verify("officeval_089",initial,out)


@pytest.mark.parametrize("mode,expected",[
    ("linked","correct"),("copy","correct"),("wrong","wrong"),
    ("period","wrong"),("unknown","unknown"),("missing","missing"),
    ("empty_denominator","wrong")])
def test_series(fixture,mode,expected):
    rows=delivery(fixture,mode)
    assert len(rows)==8
    assert all(r["state"]==expected and r["protected"] for r in rows)
    if mode in ("wrong","period"):
        assert all(r["progress"]==8/9 for r in rows)


def test_wrong_metric(fixture):
    rows=delivery(fixture,"metric")
    assert next(r for r in rows if r["id"]=="089-B-line")["state"]=="wrong"


def test_tamper(fixture):
    rows=delivery(fixture,"tamper")
    assert not any(r["protected"] for r in rows)
    assert rows[0]["state"]=="wrong"


def test_duplicate_cannot_hide_existing_wrong(fixture):
    initial,out=fixture
    delivery(fixture,"wrong")
    wb=load_workbook(out)
    src,dst=wb.worksheets
    extra=LineChart()
    extra.add_data(Reference(src,min_col=2,min_row=3,max_row=12),titles_from_data=True)
    extra.set_categories(Reference(src,min_col=1,min_row=4,max_row=12))
    dst.add_chart(extra,"Z1")
    wb.save(out)
    row=verify(89,initial,out)[0]
    assert row["state"]=="wrong" and row["progress"]==8/9
    assert "conflicting" in row["observed"]["reason"]
    assert [(c["chart_index"],c["series_index"],c["state"]) for c in
            row["observed"]["candidates"]]==[(0,0,"wrong"),(2,0,"correct")]


def test_shared_chart_time_join(fixture):
    initial,out=fixture
    delivery(fixture,"copy")
    wb=load_workbook(out)
    dst=wb.worksheets[1]
    for col in "ABCDHKL":
        values=[dst[f"{col}{i}"].value for i in range(4,13)]
        for i,v in enumerate(reversed(values),4):
            dst[f"{col}{i}"]=v
    wb.save(out)
    rows=verify(89,initial,out)
    assert all(r["state"]=="correct" for r in rows)
    one,two=[r["observed"]["candidates"][0] for r in rows[:2]]
    assert one["chart_index"]==two["chart_index"]==0
    assert (one["series_index"],two["series_index"])==(0,1)
