"""Prepare and score blinded rework on the three equal-call routes. No API calls."""
import argparse
from pathlib import Path

from .demo2_equal_calls import ARMS, assess, public_case
from .demo2_blind_contrast import stratify
from .demo2_rework_study import load, render_forms, score_forms, write
from .demo2_split_exception import digest, score

VERSION = "equal-call-rework-v1"


def prepare(spec, run):
    freeze = load(run / "freeze.json")
    cases = spec["pairs"]
    if (freeze["case_digest"] != digest(spec) or len({c["id"] for c in cases}) != 3
            or len(cases) != 3 or any(len(c["variants"]) != 2 for c in cases)):
        raise ValueError("Expected three frozen families with two variants each")
    forms = {}
    for slot in range(6):
        half, shift = divmod(slot, 3)
        tasks = []
        for pos in range(3):
            # Reverse the second block: all six route orders, each family/route twice per position.
            step = 2 - pos if half else pos
            family = (step + shift) % 3
            arm = ARMS[(step + 2 * shift) % 3]
            case = cases[family]
            variants = case["variants"]
            stops = [any(opts[v["values"][i]] == "待核对" for i, opts in enumerate(case["fields"].values()))
                     for v in variants]
            if sorted(stops) != [False, True]:
                raise ValueError("Expected one answerable and one local-stop variant per family")
            variant = 1 + stops.index(bool((half + family) % 2))
            g = case["variants"][variant - 1]
            task, body, annex, names = public_case(case, g)
            row = load(run / f"{case['id']}-{variant}-{arm}.json")
            stages = ["draft", "critique", "revision"] if arm == "full_history" else ["body", "annex", "merge"]
            if ((row["case"], row["variant"], row["arm"]) != (case["id"], variant, arm)
                    or [c["stage"] for c in row["calls"]] != stages or not row["score"]["schema"]):
                raise ValueError("Mismatched route, missing call, or unrepresentable draft")
            draft = {c["field"]: {"value": c["value"], "refs": c["refs"]} for c in row["score"]["cells"]}
            if assess({"items": draft}, case, g, names) != row["score"]:
                raise ValueError("Reconstructed fields do not match frozen scores")
            gold = {"values": g["values"], "field_order": list(task["fields"])}
            for key in ("required", "optional"):
                gold[key] = [[names[r] for r in refs] for refs in g[key]]
            rescored = score({"items": draft}, task["fields"], gold)
            for cell in row["score"]["cells"]:
                val = rescored["fields"][cell["field"]]
                if (val["value"], val["refs"]) != (cell["value_ok"], cell["refs_ok"]):
                    raise ValueError("Blind rubric diverges from frozen field or citation judgment")
            public = dict(code=f"F{slot+1}-{pos+1}", **task, draft=draft, sources={**body, **annex})
            tasks.append((public, arm, case["id"], variant, gold))
        forms[str(slot+1)] = tasks
    payload = dict(version=VERSION, freeze=freeze, forms=forms)
    return dict(study=digest(payload), payload=payload)


def unpack(key):
    payload = key["payload"]
    if payload["version"] != VERSION or digest(payload) != key["study"]:
        raise ValueError("Wrong study or changed organizer key")
    forms = {int(f): tasks for f, tasks in payload["forms"].items()}
    if any(list(p["fields"]) != g["field_order"] for tasks in forms.values() for p, _, _, _, g in tasks):
        raise ValueError("Field order differs from frozen rubric")
    return forms


def interpret_rework(result, forms=None):
    """Describe burden on the submitted drafts, not an effect or a routing policy."""
    records = {(r["case"], r["variant"], r["arm"]): r for r in result["records"]}
    comparisons = {}
    for base, delta in result["isolated_minus_baseline_paired_sums"].items():
        differences = []
        for (case, variant, arm), row in sorted(records.items()):
            other = records.get((case, variant, base))
            if arm != "isolated" or other is None:
                continue
            differences.append(dict(case=case, variant=variant,
                lost_delivery=bool(other["final_pass"] and not row["final_pass"]),
                newly_wrong=sorted(set(row["wrong_final_fields"]) - set(other["wrong_final_fields"])),
                newly_guessed=sorted(set(row["guessed_final_fields"]) - set(other["guessed_final_fields"])),
                newly_deferred=sorted(set(row["falsely_stopped_final_fields"]) - set(other["falsely_stopped_final_fields"]))))
        harms = [d for d in differences if d["lost_delivery"] or d["newly_wrong"] or d["newly_guessed"] or d["newly_deferred"]]
        if not delta["n"]:
            state = "no_pairs"
        elif harms:
            state = "paired_quality_or_safety_loss"
        elif delta["fields_changed"] >= 0:
            state = "no_fewer_edits"
        elif delta["source_opens"] > 0:
            state = "fewer_edits_more_source_opens"
        else:
            state = "fewer_edits_on_observed_pairs"
        comparisons[base] = dict(pairs=delta["n"], observation=state, adverse_pairs=harms)
    if not result["complete"]:
        overall = "awaiting_forms"
    elif all(c["observation"] == "fewer_edits_on_observed_pairs" for c in comparisons.values()):
        overall = "descriptive_rework_signal_only"
    else:
        overall = "no_consistent_burden_advantage"
    readout=dict(status=overall, comparisons=comparisons)
    if forms is not None:
        readout["contrast_basis"]="same visible task, evidence, options and initial checks; form ID, sequence and reviewer may differ"
        readout["range_condition"]="both final drafts pass on every planned pair in the stratum; distinct final changed fields, not editing events or minutes"
        readout["material_contrasts"]=stratify(forms,result)
        if overall=="descriptive_rework_signal_only":
            for entry in readout["material_contrasts"].values():
                diff=entry["strata"]["different"]
                obs=diff["observed_sums"]
                if (not obs or obs["both_deliverable"]!=diff["planned"] or
                        obs["changed_fields"]>=0 or obs["opens"]>0):
                    readout["status"]="aggregate_advantage_not_supported_on_changed_drafts"
                    break
    return readout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="cmd", required=True)
    prep = actions.add_parser("build")
    for name in ("cases", "run", "dest"):
        prep.add_argument(name, type=Path)
    collect = actions.add_parser("score")
    for name in ("key", "dest"):
        collect.add_argument(name, type=Path)
    collect.add_argument("responses", type=Path, nargs="*")
    args = parser.parse_args()
    if args.cmd == "build":
        key = prepare(load(args.cases), args.run)
        forms = unpack(key)
        args.dest.mkdir(parents=True, exist_ok=False)
        write(args.dest / "organizer-key.json", key)
        render_forms(forms, key["study"], args.dest / "participants")
    else:
        key = load(args.key)
        forms=unpack(key)
        result = score_forms(forms, key["study"], ARMS, [load(p) for p in args.responses],
                             defer_option="待核对")
        write(args.dest, dict(version=VERSION, study=key["study"], **result,
                              rework_readout=interpret_rework(result,forms)))


if __name__ == "__main__":
    main()
