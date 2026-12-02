from copy import deepcopy

import pytest

from scripts.experiments.demo2_public_preset_routes import fixed, score


def data():
    return ({"入职时间表":{"A14":{"入职日期":"4月07日","岗位系列":"研发","特殊备注":"待办"}},
             "文本评测岗位JD":{"J2":"必要项：甲或者乙","J3":"加分项：丙"}},
            {"往来明细":{"列名":["方向","期初余额","本期借方","本期贷方","方向","期末余额"],
                       "F3":["借","50","0","","贷","60"]}})


def test_schema_is_not_business_correctness():
    gold=fixed(*data())
    assert gold["财务"]["期初方向"]=="借" and gold["财务"]["期末方向"]=="贷"
    assert score(gold,gold)["usable"]
    for label,bad in [("期末方向","借"),("本期借方",""),("本期贷方","0")]:
        out=deepcopy(gold)
        out["财务"][label]=bad
        v=score(out,gold)
        assert v["shape"] and v["field_errors"]==["财务."+label] and not v["usable"]
    out=deepcopy(gold)
    out["招聘"]["必备条件"]=["甲且乙"]
    out["招聘"]["依据"]=["J3"]
    assert score(out,gold)["field_errors"]==["招聘.必备条件"]
    assert score(out,gold)["ref_errors"]==["招聘"]
    out=deepcopy(gold)
    out["招聘"]["必备条件"]=["必要项：甲或者乙"]
    assert score(out,gold)["usable"]
    out["行政"]["未要求字段"]="xx"
    assert not score(out,gold)["shape"]


def test_unknown_layout_cannot_use_template():
    l,r=data()
    r["往来明细"]["列名"][0]="期别"
    with pytest.raises(ValueError,match="layout"): fixed(l,r)
    assert not score({},fixed(*data()))["usable"]
