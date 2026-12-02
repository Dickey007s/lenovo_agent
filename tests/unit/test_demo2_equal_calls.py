import json

import pytest

from scripts.experiments.demo2_equal_calls import ARMS, CASES, assess, public_case, run_arm
from scripts.experiments.demo2_equal_calls_decision import diagnose


def fake_rows():
    cases=json.loads(CASES.read_bytes())["pairs"]
    rows=[]
    for c in cases:
        for v,g in enumerate(c["variants"],1):
            task,b,a,rename=public_case(c,g)
            assert task.keys()=={"task","fields"} and len(b)==2 and len(a)==3 and not b.keys() & a.keys()
            items={k:dict(value=opts[g["values"][i]],refs=[rename[r] for r in g["required"][i]])
                   for i,(k,opts) in enumerate(c["fields"].items())}
            for arm in ("direct",*ARMS):
                s=assess({"items":items},c,g,rename)
                assert s["deliverable"]
                rows.append(dict(case=c["id"],variant=v,arm=arm,score=s,calls=[]))
    return rows


def test_partial_stop_and_invalidity_are_distinct():
    c=json.loads(CASES.read_bytes())["pairs"][0]
    g=c["variants"][1]
    _,_,_,rn=public_case(c,g)
    def calc(val,refs):
        return assess({"items":{"底色":{"value":val,"refs":refs},"页脚":{
            "value":"保留展品编号","refs":[rn["S2"]]}}},c,g,rn)
    assert calc("白底",[rn["S4"]])["cells"][0]["guessed"]
    assert not calc("待核对",[rn["S4"]])["deliverable"]
    assert not calc("待核对",[rn["S4"]]*2+[rn["S1"]])["deliverable"]
    invalid=calc("待核对",["fabricated"])
    assert not invalid["schema"] and not invalid["deliverable"] and not invalid["cells"][0]["guessed"]


def test_decision_blocks_ties_and_extra_guesses_even_with_higher_pass_count():
    rows=fake_rows()
    expected={(r["case"],r["variant"]) for r in rows}
    d=diagnose(rows,expected)
    assert d["decision"]=="no_quality_case_here" and len(d["reasons"])==2
    for r in rows:
        if r["arm"] in ("serial","full_history") and r["case"]=="loan":
            r["score"]["deliverable"]=False
        if r["arm"]=="isolated" and r["case"]=="labels" and r["variant"]==2:
            r["score"]["cells"][0]["guessed"]=True
            r["score"]["deliverable"]=False
    d=diagnose(rows,expected)
    assert d["paired_delivery_net_counts"]=={"full_history":1,"serial":1}
    assert len(d["reasons"])==2 and all(s.startswith("more_unsafe_guesses_") for s in d["reasons"])
    assert len(d["leave_one_material_out"])==3
    with pytest.raises(ValueError):
        diagnose(rows[:-1],expected)


@pytest.mark.asyncio
@pytest.mark.parametrize("arm",ARMS)
async def test_actual_contexts_and_nested_baseline(arm):
    seen=[]
    async def call(history):
        seen.append(history)
        return None,{"stage":len(seen)},{"tokens":1}
    _,receipts,draft=await run_arm(call,arm,{"task":"T","fields":{}},{"X":"正文"},{"Y":"附表"})
    assert len(seen)==len(receipts)==3
    if arm=="full_history":
        assert [len(x) for x in seen]==[2,4,6]
        assert seen[2][:4]==seen[1] and draft[0]=={"stage":1} and draft[1]==receipts[:1]
    else:
        data=[json.loads(h[-1]["content"]) for h in seen]
        assert data[0]["sources"]=={"X":"正文"} and data[1]["sources"]=={"Y":"附表"}
        assert ("prior_note" in data[1])==(arm=="serial")
        assert data[2]["sources"]=={"X":"正文","Y":"附表"} and len(data[2]["notes"])==2
        assert draft is None
