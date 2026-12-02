import json

import pytest

from scripts.experiments.demo2_context_exposure import SPEC, exposure, fixed, grade, groups

MANIFEST = json.loads(SPEC.read_bytes())


@pytest.mark.parametrize("case", MANIFEST["cases"], ids=lambda c:c["id"])
def test_projection_and_separation_control_different_exposures(case):
    fields = MANIFEST["fields"]
    for name, markers, mixed, calls in [("full_joint",4,1,1),("full_separate",4,0,2),
                                        ("project_joint",0,1,1),("project_separate",0,0,2)]:
        seen = set()
        combined = 0
        packs = list(groups(case, fields, name))
        assert len(packs) == calls
        for keys, msgs in packs:
            body = json.loads(msgs[1]["content"])
            assert set(body)=={"目标批次","所求字段","资料"} and "expected" not in msgs[1]["content"]
            for domain, rows in body["资料"].items():
                assert fields[domain] in keys
                assert [r["行号"] for r in rows]==[r["行号"] for r in case["tables"][domain]]
            x=exposure(msgs,case)
            seen.update(x["markers"])
            combined+=int(len(x["domains"])==2)
        assert (len(seen), combined)==(markers,mixed)


@pytest.mark.parametrize("case", MANIFEST["cases"], ids=lambda c:c["id"])
def test_local_baseline_without_access_to_answer_key(case):
    data = {k:v for k,v in case.items() if k!="expected"}
    result = fixed(data,MANIFEST["fields"])
    assert grade([(list(result),result)],case["expected"])["passed"]


def test_no_partial_merge_or_false_green_on_duplicate_refs_or_returned_fields():
    expected={"A":{"值":"0","行号":["X"]}, "B":{"值":"待核对","行号":["Y","Z"]}}
    good=lambda key:{key:expected[key]}
    assert grade([(["A"],good("A")),(["B"],good("B"))],expected)["passed"]
    for parts in [ [(["A"],good("A"))], [(["A"],expected)], [(["A"],None),(["B"],good("B"))],
                   [(["A"],good("A")),(["A"],good("A"))],
                   [(["A","B"],{**expected,"B":{"值":"待核对","行号":["Y","Z","Z"]}})]]:
        assert not grade(parts,expected)["schema"]
    assert not grade([(["A","B"],{**expected,"B":{"值":"待核对","行号":["Y"]}})],expected)["passed"]
