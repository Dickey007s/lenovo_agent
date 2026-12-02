from copy import deepcopy
from openpyxl import Workbook
from openpyxl.chart import LineChart, PieChart, Reference

from scripts.experiments.officeval_cs_scope import scope


def _chart(ws,kind,anchor,col=2):
    c = kind()
    c.add_data(Reference(ws,min_col=col,min_row=1,max_row=4),titles_from_data=True)
    c.set_categories(Reference(ws,min_col=1,min_row=2,max_row=4))
    ws.add_chart(c,anchor)
    return c


def _seed(path,finance=False):
    w=Workbook()
    s=w.create_sheet("Charts") if finance else w.active
    for row in [("period","毛利率","净利率"),("2023",1,4),("2024",2,5),("2025",3,6)]:
        s.append(row)
    _chart(s,LineChart,"F1")
    _chart(s,PieChart,"F12",3)
    w.save(path)
    return w,s


def test_survey_scope_reordering_duplicates_and_hidden_edits(tmp_path):
    a,b=tmp_path/"a.xlsx",tmp_path/"b.xlsx"
    w,s=_seed(a)
    r={"id":"q6_chart","metric":"question_chart","observed":{"question":6,"anchor_rows":[20,30]},"source_refs":["Sheet!A20:C30"]}
    _chart(s,PieChart,"F21")
    s._charts.reverse()
    w.save(b)
    assert scope(97,a,b,[r])["ok"]
    _chart(s,PieChart,"G22")
    w.save(b)
    assert not scope(97,a,b,[r])["ok"]
    s._charts.pop()
    s["B3"]=100
    w.save(b)
    assert not scope(97,a,b,[r])["ok"]
    s["B3"]=2
    s._charts.pop()
    w.save(b)
    assert not scope(97,a,b,[r])["ok"]


def test_finance_existing_series_cannot_be_duplicated_or_relabelled(tmp_path):
    a,b=tmp_path/"a.xlsx",tmp_path/"b.xlsx"
    w,s=_seed(a,True)
    r={"metric":"毛利率","chart_kind":"line","state":"wrong","observed":{"candidates":[
        {"chart_index":0,"plot_index":0,"series_index":0,"label":"毛利率"}]}}
    s["B2"]=17
    w.save(b)
    assert scope(89,a,b,[r])["ok"]
    r2=deepcopy(r)
    r2["observed"]["candidates"][0]["chart_index"]=1
    assert not scope(89,a,b,[r2])["ok"]
    _chart(s,LineChart,"L20")
    w.save(b)
    assert not scope(89,a,b,[r])["ok"]
    s._charts.pop()
    s._charts[0].anchor="H1"
    w.save(b)
    assert not scope(89,a,b,[r])["ok"]


def test_missing_finance_series_only_once(tmp_path):
    a,b=tmp_path/"a.xlsx",tmp_path/"b.xlsx"
    w,s=_seed(a,True)
    s._charts.clear()
    w.save(a)
    r={"metric":"毛利率","chart_kind":"line","state":"missing","observed":{}}
    _chart(s,LineChart,"F2")
    w.save(b)
    assert scope(89,a,b,[r])["ok"]
    _chart(s,LineChart,"L10")
    w.save(b)
    assert not scope(89,a,b,[r])["ok"]
