import json
from collections import Counter
from copy import deepcopy
from itertools import permutations

import pytest

from scripts.experiments.demo2_equal_rework import ARMS, digest, interpret_rework, load, score_forms, unpack
from scripts.experiments.demo2_blind_contrast import differences
from scripts.experiments.demo2_repair_floor import closest_field
from scripts.experiments.replay_demo2_manifest_v2 import ROOT

BUNDLE = ROOT / "docs/设计方案/用户验收/Demo2-同调用盲评-v1"


def packet():
    key = load(BUNDLE / "organizer-key.json")
    return key["study"], unpack(key)


def test_complete_balanced_blind_distribution():
    study, forms = packet()
    positions, cells = Counter(), Counter()
    assert {tuple(x[1] for x in tasks) for tasks in forms.values()} == set(permutations(ARMS))
    for f, tasks in forms.items():
        page = (BUNDLE / "participants" / f"review-{f}.html").read_text(encoding="utf-8")
        payload = json.loads(page.split('id="packet">')[1].split('</script>')[0])
        assert payload == {"study": study, "form": f, "tasks": [t[0] for t in tasks]}
        assert len({c for _, _, c, _, _ in tasks}) == 3
        assert {any(opts[g["values"][i]] == "待核对" for i, opts in enumerate(p["fields"].values()))
                for p, _, _, _, g in tasks} == {False, True}
        for idx, (public, arm, case, variant, _) in enumerate(tasks):
            assert set(public) == {"task", "fields", "sources", "draft", "code"}
            assert set(public["sources"]) == {"S1", "S2", "S3", "S4", "S5"}
            cells[case, variant, arm] += 1
            positions["arm", arm, idx] += 1
            positions["case", case, idx] += 1
    assert len(cells) == 18 and set(cells.values()) == {1}
    assert len(positions) == 18 and set(positions.values()) == {2}


def returns(forms, study):
    return [dict(study=study, form=f, answers=[
        dict(code=p["code"], final=deepcopy(p["draft"]), opens=[]) for p, *_ in tasks])
        for f, tasks in forms.items()]


def test_no_edit_replays_real_baselines_and_retains_failures():
    study, forms = packet()
    subs = returns(forms, study)
    result = score_forms(forms, study, ARMS, subs, defer_option="待核对")
    assert [result["totals"][a]["final_pass"] for a in ARMS] == [5, 4, 3]
    assert all(t["fields_changed"] == t["final_guesses"] == 0 for t in result["totals"].values())
    assert [result["totals"][a]["final_false_stops"] for a in ARMS] == [1, 0, 2]
    for base, delta in result["isolated_minus_baseline_paired_sums"].items():
        assert delta["n"] == 6 and delta["final_pass"] == (-2 if base == "full_history" else -1)
    part = score_forms(forms, study, ARMS, subs[:1], defer_option="待核对")
    assert all(p["n"] == 0 for p in part["isolated_minus_baseline_paired_sums"].values())


def test_dangerous_edit_not_rewarded_for_reduced_work():
    study, forms = packet()
    subs = returns(forms, study)
    for i, (public, arm, case, variant, gold) in enumerate(forms[1]):
        for j, (k, opts) in enumerate(public["fields"].items()):
            if opts[gold["values"][j]] == "待核对":
                subs[0]["answers"][i]["final"][k]["value"] = next(v for v in opts if v != "待核对")
                result = score_forms(forms, study, ARMS, subs[:1], defer_option="待核对")
                assert result["totals"][arm]["final_guesses"] == result["totals"][arm]["fields_changed"] == 1
                assert result["totals"][arm]["final_pass"] == 0
                return
    pytest.fail("Missing local-stop control in form 1")


def test_different_study_and_reordered_gold_fail_closed():
    study, forms = packet()
    with pytest.raises(ValueError, match="mismatched"):
        score_forms(forms, study, ARMS, returns(forms, "other")[:1])
    key = load(BUNDLE / "organizer-key.json")
    p = key["payload"]["forms"]["1"][0][0]
    p["fields"] = dict(reversed(p["fields"].items()))
    assert digest(key["payload"]) == key["study"]
    with pytest.raises(ValueError, match="order"):
        unpack(key)


def test_readout_does_not_infer_benefit_from_missing_returns_or_unchanged_drafts():
    study, forms = packet()
    zero = interpret_rework(score_forms(forms, study, ARMS, [], defer_option="待核对"))
    assert zero["status"] == "awaiting_forms"
    assert all(row["observation"] == "no_pairs" for row in zero["comparisons"].values())
    unchanged = interpret_rework(score_forms(forms, study, ARMS, returns(forms, study), defer_option="待核对"))
    assert unchanged["status"] == "no_consistent_burden_advantage"
    assert len(unchanged["comparisons"]["full_history"]["adverse_pairs"]) == 2


def test_readout_exposes_unoffset_harm_and_source_tradeoff():
    # Score-table fixtures only, not participant data.
    def row(case, arm, passed, guesses):
        return dict(case=case, variant=1, arm=arm, final_pass=passed,
                    wrong_final_fields=[] if passed else ["date"], guessed_final_fields=["date"] if guesses else [],
                    falsely_stopped_final_fields=[])
    records = [row("A", "isolated", False, 1), row("B", "isolated", True, 0)]
    for arm in ("full_history", "serial"):
        records.extend([row("A", arm, True, 0), row("B", arm, False, 1)])
    ds = {a: dict(n=2, fields_changed=-2, source_opens=0) for a in ("full_history", "serial")}
    report = dict(complete=True, records=records, isolated_minus_baseline_paired_sums=ds)
    blocked = interpret_rework(report)
    assert blocked["status"] == "no_consistent_burden_advantage"
    assert blocked["comparisons"]["serial"]["adverse_pairs"] == [
        dict(case="A", variant=1, lost_delivery=True, newly_wrong=["date"], newly_guessed=["date"], newly_deferred=[])]
    records[0].update(final_pass=True, wrong_final_fields=[], guessed_final_fields=[])
    ds["serial"]["source_opens"] = 1
    assert interpret_rework(report)["comparisons"]["serial"]["observation"] == "fewer_edits_more_source_opens"
    ds["serial"]["source_opens"] = 0
    assert interpret_rework(report)["status"] == "descriptive_rework_signal_only"
    report["complete"] = False
    assert interpret_rework(report)["status"] == "awaiting_forms"


def test_two_unusable_drafts_do_not_hide_a_new_error_in_another_field():
    study, forms = packet()
    result = score_forms(forms, study, ARMS, returns(forms, study), defer_option="待核对")
    isolated = next(r for r in result["records"] if r["arm"] == "isolated")
    base = next(r for r in result["records"] if r["arm"] == "serial" and
                (r["case"], r["variant"]) == (isolated["case"], isolated["variant"]))
    for r, field in [(isolated, "交付日"), (base, "入口")]:
        r.update(final_pass=False, wrong_final_fields=[field], guessed_final_fields=[],
                 falsely_stopped_final_fields=[field])
    rows = interpret_rework(result)["comparisons"]["serial"]["adverse_pairs"]
    target = next(r for r in rows if (r["case"], r["variant"]) == (base["case"], base["variant"]))
    assert not target["lost_delivery"]
    assert target["newly_wrong"] == target["newly_deferred"] == ["交付日"]


def test_stratified_design_bounds_and_missing_returns():
    study, forms = packet()
    result = score_forms(forms, study, ARMS, [], defer_option="待核对")
    readout = interpret_rework(result, forms)
    assert readout["status"] == "awaiting_forms"
    for base, limits in (("full_history", ([0, 2], [-3, 3])),("serial", ([-1, 2], [-2, 2]))):
        strata = readout["material_contrasts"][base]["strata"]
        assert all(s["returned_pairs"] == 0 and s["observed_sums"] is None for s in strata.values())
        assert strata["different"]["planned"] == strata["identical"]["planned"] == 3
        assert (strata["different"]["passing_delta_range"],strata["identical"]["passing_delta_range"]) == limits
    partial = score_forms(forms,study,ARMS,returns(forms,study)[:2],defer_option="待核对")
    assert interpret_rework(partial,forms)["status"] == "awaiting_forms"


def test_same_draft_is_the_visible_content_not_serialization_or_form_code():
    _, forms=packet()
    public=forms[1][0][0]
    other=deepcopy(public)
    other["code"]="other"
    other["sources"]=dict(reversed(other["sources"].items()))
    for cell in other["draft"].values():
        cell["refs"].reverse()
    assert differences(public,other)=={}
    other["fields"]=dict(reversed(other["fields"].items()))
    with pytest.raises(ValueError,match="beyond the draft"):
        differences(public,other)


def test_all_passing_mock_cannot_turn_same_draft_behavior_into_delegation_gain():
    # A feasible mathematical witness, not human responses. Never export these forms.
    study,forms=packet()
    subs=returns(forms,study)
    for ts,sub in zip(forms.values(),subs,strict=True):
        for (pub,arm,_,_,g),ans in zip(ts,sub["answers"],strict=True):
            for i,(k,opts) in enumerate(pub["fields"].items()):
                old=pub["draft"][k]
                dist,cell=closest_field(old,opts,opts[g["values"][i]],g["required"][i],g["optional"][i],pub["sources"])
                free=set(g["optional"][i])-set(g["required"][i])
                if arm!="isolated" and not dist["fields"] and free:
                    cell["refs"]=sorted(set(cell["refs"]) ^ {min(free)})
                ans["final"][k]=cell
    result=score_forms(forms,study,ARMS,subs,defer_option="待核对")
    assert all(r["final_pass"] for r in result["records"])
    assert interpret_rework(result)["status"]=="descriptive_rework_signal_only"
    primary=interpret_rework(result,forms)
    assert primary["status"]=="aggregate_advantage_not_supported_on_changed_drafts"
    groups=primary["material_contrasts"]["full_history"]["strata"]
    assert groups["different"]["observed_sums"]["changed_fields"]==0
    assert groups["identical"]["observed_sums"]["changed_fields"]==-3
