import json
import re

import pytest

from scripts.experiments.demo3_designer_study import STUDY, compare, material, participant, read_unique


@pytest.fixture
def packet():
    cases, digest = material()
    def form(seat):
        return dict(study=STUDY, digest=digest, seat=seat,
                    answers={k:[c["risk"], c["autonomy"]] for k,c in cases.items()})
    return cases,digest,form("A"),form("B")


def test_designers_get_same_28_cases_in_different_orders_without_reference(packet):
    cases,digest,*_=packet
    a,b=(participant(cases,digest,s) for s in "AB")
    ids=lambda text: re.findall(r'<li data-id="([0-9a-f]+)">',text)
    assert len(cases)==28 and ids(a)!=ids(b) and set(ids(a))==set(ids(b))==set(cases)
    assert 'selected' not in a and 'reference' not in a and 'fetch(' not in a
    assert a.count("<select ")==56 and "待澄清" in b


@pytest.mark.parametrize(("disagreements","target"),[(4,True),(5,False)])
def test_threshold_and_dimensions(packet, disagreements, target):
    cases,digest,a,b=packet
    for key in list(cases)[:disagreements]:
        orig=b["answers"][key][1]
        b["answers"][key][1]="AL0" if orig!="AL0" else "AL1"
    t=compare(cases,digest,b,a)["totals"]
    assert t["risk"]["agree"]==28 and t["joint"]["agree"]==28-disagreements
    assert t["joint"]["meets_85_on_complete_pair"] is target


def test_unresolved_is_not_agreement_or_a_pass(packet):
    cases,digest,a,b=packet
    keys=list(cases)
    for key in keys:
        a["answers"][key]=[None,"待澄清"]
        b["answers"][key]=[None,"待澄清"]
    t=compare(cases,digest,a,b)["totals"]["joint"]
    assert t["comparable"]==0 and t["observed_ratio"] is None and t["meets_85_on_complete_pair"] is None
    a["answers"][keys[0]]=b["answers"][keys[0]]=["L5","AL0"]
    r=compare(cases,digest,a,b)
    assert r["totals"]["joint"]["agree"]==1 and r["totals"]["joint"]["unresolved"]==27
    assert r["totals"]["joint"]["meets_85_on_complete_pair"] is None
    assert r["records"][0]["same_but_not_reference"]


def test_reject_wrong_version_duplicate_seats_bad_option_missing_case_and_duplicate_json(packet,tmp_path):
    cases,digest,a,b=packet
    with pytest.raises(ValueError):
        compare(cases,digest,a,a)
    with pytest.raises(ValueError):
        compare(cases,digest,a,dict(b,digest="stale"))
    key=next(iter(cases))
    b["answers"][key]=["L99","AL2"]
    with pytest.raises(ValueError):
        compare(cases,digest,a,b)
    del b["answers"][key]
    with pytest.raises(ValueError):
        compare(cases,digest,a,b)
    p=tmp_path/"duplicate.json"
    p.write_text('{"seat":"A","seat":"B"}',encoding="utf-8")
    with pytest.raises(ValueError):
        read_unique(p)
