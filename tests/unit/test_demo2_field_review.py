import asyncio
import json

import pytest

from scripts.experiments.demo2_confirmed_cells import extract
from scripts.experiments.demo2_field_review import ARMS, DIM, SPEC, cases, classify, parse, review


def test_frozen_conditions_are_contrastive_and_keep_presence_separate_from_truth():
    items = list(cases(json.loads(SPEC.read_bytes())))
    assert len(items) == 8 and len({p["draft"] for _, p, _ in items}) == 4
    assert sum(not any(g.values()) for _, _, g in items) == 3
    for i in range(0, 8, 2):
        _, p, g = items[i]
        _, q, h = items[i+1]
        assert p["draft"] == q["draft"] and p["row"] == q["row"]
        assert set(p["required"]) < set(q["required"]) and g["wrong"] == h["wrong"]
    assert classify(None, items[0][2]) == ("invalid", False)
    assert parse({"outside":["无此字段"]}, ["outside"], {}) is None
    assert parse({"outside":["x","x"]}, ["outside"], {"x":""}) is None
    assert parse({"wrong":[]}, DIM, {"x":""}) is None


@pytest.mark.parametrize("arm", ARMS)
def test_review_cost_and_context(arm):
    _, problem, _ = next(cases(json.loads(SPEC.read_bytes())))
    calls = []
    async def call(msg):
        data = json.loads(msg[-1]["content"])
        calls.append(data)
        dims = [d for d in DIM if d+"：" in msg[0]["content"]]
        return "", dict.fromkeys(dims, []), {}
    out, receipts = asyncio.run(review(call, problem, arm))
    assert out == dict.fromkeys(DIM, [])
    assert len(calls) == len(receipts) == (1 if arm == "direct" else 2)
    assert ("前序核对结果" in calls[-1]) == (arm == "serial")
    assert all("gold" not in c for c in calls)


def test_bound_cells_preserve_blank_and_distinguish_duplicate_headings():
    preview = dict(kind="table",file_ref="ref",columns=["名称","方向","方向","发生额","联系人"],
                   rows=[dict(row_number=4,values=["甲","借","贷","","不应纳入"])])
    args = dict(file_ref="ref",row_number=4,bindings={"名称":(1,"名称"),"期初方向":(2,"方向"),
                "期末方向":(3,"方向"),"金额":(4,"发生额")}, identifiers={"名称":"甲"}, required=["期末方向","金额"])
    cells = extract(preview, **args)
    assert [(c["field"], c["value"], c["anchor"]["column"]) for c in cells] == [("期末方向","贷",3),("金额","",4)]
    assert "不应纳入" not in str(cells)
    for change in [dict(identifiers={"名称":"乙"}),dict(required=["联系人"]),dict(required=["金额","金额"]),
                   dict(row_number=5),dict(file_ref="different"),dict(bindings={"名称":(1,"名称"),"金额":(1,"名称")},required=["金额"])]:
        with pytest.raises(ValueError):
            extract(preview, **(args|change))
