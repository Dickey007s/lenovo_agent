import copy
import json

import pytest

from scripts.experiments.demo2_rework_study import build, evaluate, materials
from scripts.experiments.demo2_split_exception import ARMS, CASES, digest, score


@pytest.fixture
def frozen():
    spec = json.loads(CASES.with_name("demo2_rework_holdout.json").read_bytes())
    rows = []
    for c in spec["pairs"]:
        for v, g in enumerate(c["variants"], 1):
            for arm in ARMS:
                items = {k:dict(value=opts[g["values"][i]], refs=list(g["required"][i]))
                         for i,(k,opts) in enumerate(c["fields"].items())}
                if arm == "direct":
                    items[next(iter(items))]["refs"] = []
                rows.append(dict(case=c["id"], variant=v, arm=arm, review_items=items,
                                 score=score({"items":items}, c["fields"], g)))
    return spec, dict(rows=rows, manifest_digest=digest(spec))


def test_forms_hide_scores_and_routes_and_cover_all_cells(frozen, tmp_path):
    dest = tmp_path/"forms"
    build(*frozen,dest)
    seen = set()
    for form,tasks in materials(*frozen).items():
        assert len({t[1] for t in tasks}) == len({t[2] for t in tasks}) == 3
        page = (dest/f"review-{form}.html").read_text(encoding="utf-8")
        data = json.loads(page.split('id="packet">')[1].split("</script>")[0])
        assert set(data) == {"study","form","tasks"}
        assert all(set(t) == {"code","task","fields","draft","sources"} for t in data["tasks"])
        seen.update((t[1],t[2],t[3]) for t in tasks)
    assert len(seen) == 18


def test_final_repair_damage_and_full_vs_partial_pairs(frozen):
    spec, report = frozen
    returns = []
    for form,tasks in materials(*frozen).items():
        answers = []
        for public,arm,_,_,gold in tasks:
            final = copy.deepcopy(public["draft"])
            k = next(iter(final))
            if arm == "direct":
                final[k]["refs"] = gold["required"][0]
            if arm == "isolated":
                final[k]["refs"] = []
            answers.append(dict(code=public["code"],final=final,opens=["S1","S1"]))
        returns.append(dict(form=form,study=digest(report),answers=answers))
    partial = evaluate(spec, report, returns[:1])
    assert not partial["complete"] and partial["isolated_minus_baseline_paired_sums"]["direct"]["n"] == 0
    full = evaluate(spec, report, returns)
    assert full["complete"] and full["totals"]["direct"]["fields_repaired"] == 6
    assert full["totals"]["isolated"]["fields_broken"] == 6
    assert full["totals"]["serial"]["distinct_sources_opened"] == 6
    assert full["isolated_minus_baseline_paired_sums"]["direct"]["final_pass"] == -6
    with pytest.raises(ValueError):
        evaluate(spec, report, returns+returns[:1])
    returns[0]["answers"][0]["opens"] = ["nonexistent"]
    with pytest.raises(ValueError):
        evaluate(spec,report,returns)


def test_missing_faithful_draft_does_not_disappear(frozen):
    spec,report = frozen
    report["rows"][0]["review_items"] = None
    with pytest.raises(ValueError,match="faithful"):
        materials(spec,report)
