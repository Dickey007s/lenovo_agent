import pytest
from openpyxl import Workbook,load_workbook
from openpyxl.chart import LineChart,Reference

from scripts.experiments.officeval_cs_bind_action import edit


def setup(tmp_path):
    w=Workbook()
    s=w.active
    s.title="data"
    for r in [("p","metric","other"),("x","10%","30"),("y","20%","40")]:
        s.append(r)
    path=tmp_path/"input.xlsx"
    w.save(path)
    return w,path


def proposal(id="req",**kw):
    return dict(dict(id=id,kind="pie",source_sheet="data",categories="A2:A3",
                     values="B2:B3",target_sheet="data",anchor="E2"),**kw)


@pytest.mark.parametrize("values,expected",[("B2:B3",[0.1,0.2]),("C2:C3",[30,40])])
def test_no_oracle_substitution(tmp_path,values,expected):
    w,p=setup(tmp_path)
    r={"id":"req","anchor_rows":[1,3],"source_refs":["data!B2:B3"]}
    assert edit(w,[proposal(values=values)],[r],p)=={"applied":["req"]}
    w.save(tmp_path/"out.xlsx")
    result=load_workbook(tmp_path/"out.xlsx")
    s=result.active
    chart=s._charts[0]
    assert (chart.anchor._from.col,chart.anchor._from.row,chart.anchor.to.row)==(4,1,3)
    assert chart.title.tx.rich.p[0].r[0].t=="req"
    assert s._charts[0].ser[0].val.numRef.f=="'CS02_data'!$D$2:$D$3"
    assert [v[3] for v in list(result.worksheets[-1].values)[1:]]==expected
    assert list(s.values)==list(load_workbook(p).active.values)


@pytest.mark.parametrize("kw",[{"anchor":"E4"},{"id":"foreign"},{"values":"C3:C4"},
    {"values":"B2:C3"},{"values":"A1:Z99999"},{"categories":"A1:A3"},
    {"source_sheet":"missing"},{"values":"[external]A2:A3"},{"target_sheet":"other"}])
def test_validation_atomic(tmp_path,kw):
    w,p=setup(tmp_path)
    actions=[proposal(),proposal(**({"id":"second","anchor":"E5"}|kw))]
    with pytest.raises(ValueError):
        edit(w,actions,[{"id":"req","anchor_rows":[1,3]},
                        {"id":"second","anchor_rows":[5,8]}],p)
    assert not w.active._charts


def test_existing_and_model_chosen_wrong_range(tmp_path):
    w,p=setup(tmp_path)
    dest=w.create_sheet("plots")
    chart=LineChart()
    chart.add_data(Reference(w.active,min_col=2,min_row=1,max_row=3),titles_from_data=True)
    dest.add_chart(chart,"E22")
    own=[{"id":"req","observed":{"candidates":[dict(chart_index=0,plot_index=0,series_index=0)]}}]
    action=proposal(kind="line",target_sheet="plots",anchor="existing",values="C2:C3")
    with pytest.raises(ValueError):
        edit(w,[action|{"kind":"column"}],own,p)
    edit(w,[action],own,p)
    assert chart.ser[0].val.numRef.f=="'data'!$C$2:$C$3"
    assert chart.anchor=="E22" and chart.ser[0].tx.strRef.f=="'data'!B1"
