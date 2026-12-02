"""Retrospective triage: disagreement proposes a field to inspect, never a replacement."""
import argparse
from pathlib import Path

from .demo2_equal_rework import prepare, unpack
from .demo2_rework_study import load, materials, write
from .demo2_split_exception import score


def alerts(incumbent, reader, include_refs):
    if not incumbent or incumbent.keys() != reader.keys():
        raise ValueError("incomplete pair")
    return sorted(k for k, item in incumbent.items()
                  if item["value"] != reader[k]["value"] or include_refs
                  and sorted(item["refs"]) != sorted(reader[k]["refs"]))


def summarize(rows):
    return dict(n=len(rows),
                flagged=sum(bool(r["alerts"]) for r in rows),
                caught=sum(bool(r["errors"] and r["alerts"]) for r in rows),
                missed=sum(bool(r["errors"] and not r["alerts"]) for r in rows),
                false_alarm=sum(bool(not r["errors"] and r["alerts"]) for r in rows),
                # Catching a bad draft does not mean we pointed at its bad field.
                errors_located=sum(len(set(r["errors"]) & set(r["alerts"])) for r in rows),
                error_fields=sum(len(r["errors"]) for r in rows),
                flagged_fields=sum(len(r["alerts"]) for r in rows))


def replay(packets, main):
    pairs = {}
    for tasks in packets.values():
        for p, arm, case, variant, gold in tasks:
            group = pairs.setdefault((case, variant), {})
            if arm in group:
                raise ValueError("duplicate draft")
            group[arm] = p, gold
    output = {}
    for arm in ("serial", "isolated"):
        for include_refs in (False, True):
            rows = []
            for (case, variant), group in sorted(pairs.items()):
                first, gold = group[main]
                reader, other_gold = group[arm]
                if gold != other_gold or any(first[k] != reader[k] for k in ("fields", "sources", "task")):
                    raise ValueError("not the same task and evidence")
                flagged = alerts(first["draft"], reader["draft"], include_refs)
                truth = score({"items": first["draft"]}, first["fields"], gold)["fields"]
                wrong = sorted(k for k, v in truth.items() if not (v["value"] and v["refs"]))
                rows.append(dict(case=case, variant=variant, alerts=flagged, errors=wrong))
            output[arm + ("_with_refs" if include_refs else "_values")] = dict(summary=summarize(rows), rows=rows)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("equal_run", "holdout_report", "new_output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    here = Path(__file__).parent
    equal = unpack(prepare(load(here / "demo2_equal_calls_cases.json"), args.equal_run))
    other = materials(load(here / "demo2_rework_holdout.json"), load(args.holdout_report))
    write(args.new_output, dict(scope="retrospective_alert_only_not_corrected_or_human_reviewed",
                                equal_input=args.equal_run.name, second_input=args.holdout_report.name,
                                equal=replay(equal, "full_history"), second=replay(other, "direct")))
