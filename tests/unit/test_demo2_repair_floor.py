from itertools import combinations
from copy import deepcopy

import pytest

from scripts.experiments.demo2_repair_floor import closest_field, passing_field_ranges
from scripts.experiments.demo2_equal_rework import ARMS, unpack
from scripts.experiments.demo2_rework_study import load, score_forms
from scripts.experiments.replay_demo2_manifest_v2 import ROOT
from scripts.experiments.demo2_split_exception import score


def subsets(values):
    return [set(t) for n in range(len(values) + 1) for t in combinations(values, n)]


def test_formula_matches_exhaustive_valid_form_states():
    refs = {"a", "b", "c"}
    selections = subsets(refs)
    opts = ["v", "pending"]
    # For each rubric, enumerate actual passing states via the original scoring function.
    for required in selections:
        for optional in subsets(refs - required):
            gold = {"values":[0], "required":[required], "optional":[optional]}
            passing = [(val, rr) for val in opts for rr in selections if score(
                {"items":{"f":{"value":val, "refs":list(rr)}}}, {"f":opts}, gold)["deliverable"]]
            for start in opts:
                for old in selections:
                    counts, target = closest_field({"value":start, "refs":list(old)}, opts, "v", required, optional, refs)
                    best = min(int(start != val) + len(old ^ rr) for val,rr in passing)
                    assert counts["controls"] == best
                    assert counts["fields"] == int(best > 0)
                    assert (target["value"], set(target["refs"])) in passing


@pytest.mark.parametrize("refs", [["a","a"], ["not on form"]])
def test_unrepresentable_draft_is_not_an_easy_zero(refs):
    with pytest.raises(ValueError):
        closest_field({"value":"v", "refs":refs}, ["v"], "v", set(), set(), {"a"})


def test_extremes_attainable_under_the_actual_collection_scorer():
    key = load(ROOT / "docs/设计方案/用户验收/Demo2-同调用盲评-v1/organizer-key.json")
    forms = unpack(key)
    ranges = passing_field_ranges(key)
    for endpoint in ("minimum","maximum"):
        returns = []
        for form, tasks in forms.items():
            answers = []
            for p, arm, case, v, g in tasks:
                final = deepcopy(p["draft"])
                for i,(k,opts) in enumerate(p["fields"].items()):
                    needed, optional = set(g["required"][i]), set(g["optional"][i])-set(g["required"][i])
                    cell = final[k]
                    old = set(cell["refs"])
                    cell["value"] = opts[g["values"][i]]
                    refs = needed | (old & optional)
                    if endpoint == "maximum" and optional:
                        refs = needed | (optional - old)
                    cell["refs"] = sorted(refs)
                answers.append(dict(code=p["code"],final=final,opens=[]))
            returns.append(dict(study=key["study"],form=form,answers=answers))
        result = score_forms(forms,key["study"],ARMS,returns,defer_option="待核对")
        for arm in ARMS:
            assert result["totals"][arm]["final_pass"] == 6
            assert result["totals"][arm]["fields_changed"] == ranges["by_arm"][arm][endpoint]
        for r in result["records"]:
            assert r["changed_fail_to_fail"] == r["fields_broken"] == 0
            assert r["fields_changed"] == r["fields_repaired"] + r["changed_pass_to_pass"]
