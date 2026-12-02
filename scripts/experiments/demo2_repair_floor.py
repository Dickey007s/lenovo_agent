"""Organizer-only diagnostic: distance to a passing form, not a participant response."""
import argparse
from pathlib import Path

from .demo2_equal_rework import ARMS, unpack
from .demo2_rework_study import load, write
from .demo2_split_exception import score

MEASURES = ("fields", "change_value", "add_ref", "remove_ref", "controls")


def closest_field(draft, options, expected, required, optional, offered):
    old = set(draft["refs"])
    required, optional, offered = map(set, (required, optional, offered))
    if (len(old) != len(draft["refs"]) or not (old | required | optional) <= offered
            or draft["value"] not in options or expected not in options):
        raise ValueError("Draft or rubric not representable by the blind form")
    add = required - old
    remove = old - (required | optional)
    change_value = draft["value"] != expected
    edits = len(add) + len(remove) + int(change_value)
    return ({"fields": int(edits > 0), "change_value": int(change_value), "add_ref": len(add),
             "remove_ref": len(remove), "controls": edits},
            {"value": expected, "refs": sorted((old - remove) | add)})


def totals(rows):
    return {k: sum(r[k] for r in rows) for k in MEASURES}


def analyze(key):
    forms = unpack(key)
    rows = []
    for form, tasks in sorted(forms.items()):
        for public, arm, case, variant, gold in tasks:
            fields, target = {}, {}
            for i, (name, opts) in enumerate(public["fields"].items()):
                fields[name], target[name] = closest_field(
                    public["draft"][name], opts, opts[gold["values"][i]], gold["required"][i],
                    gold["optional"][i], public["sources"])
            total = totals(fields.values())
            if (not score({"items": target}, public["fields"], gold)["deliverable"] or
                    score({"items": public["draft"]}, public["fields"], gold)["deliverable"] != (total["controls"] == 0)):
                raise ValueError("Constructed distance disagrees with frozen delivery rubric")
            rows.append(dict(form=form, code=public["code"], arm=arm, case=case, variant=variant,
                             by_field=fields, passing_target=target, **total))
    index = {(r["case"], r["variant"], r["arm"]): r for r in rows}
    pairs = sorted({(r["case"], r["variant"]) for r in rows})
    if len(rows) != 18 or len(pairs) != 6 or any((c, v, a) not in index for c, v in pairs for a in ARMS):
        raise ValueError("Expected exactly six complete triples")
    paired = {base: [dict(case=c, variant=v, **{k: index[c,v,"isolated"][k]-index[c,v,base][k]
                                               for k in MEASURES}) for c,v in pairs]
              for base in ARMS if base != "isolated"}
    return {"study": key["study"], "kind": "organizer_only_oracle_distance_not_human_responses",
            "rows": rows,
            "by_arm": {a: totals([r for r in rows if r["arm"] == a]) for a in ARMS},
            "isolated_minus_baseline": paired}


def passing_field_ranges(key):
    """Exact range of the study's endpoint conditional on every returned field passing."""
    forms = unpack(key)
    floor = {r["code"]: r for r in analyze(key)["rows"]}
    rows = []
    for tasks in forms.values():
        for public, arm, case, variant, gold in tasks:
            row = floor[public["code"]]
            # A field that already passes can differ in another passing submission iff
            # at least one citation can be toggled without changing required evidence.
            flexible = [name for i,name in enumerate(gold["field_order"])
                        if not row["by_field"][name]["fields"] and set(gold["optional"][i]) - set(gold["required"][i])]
            rows.append(dict(case=case,variant=variant,arm=arm,minimum=row["fields"],
                             maximum=row["fields"]+len(flexible),optional_on_passing_fields=flexible))
    bounds = {arm: {k: sum(r[k] for r in rows if r["arm"] == arm) for k in ("minimum","maximum")}
              for arm in ARMS}
    iso = bounds["isolated"]
    return dict(study=key["study"],condition="all 18 final drafts pass; field changes versus original, not editing events",
                by_arm=bounds, isolated_minus_baseline={base:{"minimum":iso["minimum"]-bounds[base]["maximum"],
                    "maximum":iso["maximum"]-bounds[base]["minimum"]} for base in ARMS if base!="isolated"},rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", type=Path)
    parser.add_argument("new_output", type=Path)
    parser.add_argument("--passing-range", action="store_true", help="Bound final changed fields, not human effort")
    args = parser.parse_args()
    report = (passing_field_ranges if args.passing_range else analyze)(load(args.key))
    write(args.new_output, report)
    print(report["by_arm"])
