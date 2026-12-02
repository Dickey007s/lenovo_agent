"""Compare frozen value and reference checks coordinate by coordinate, without a utility weight."""
import argparse
from pathlib import Path

from .demo2_equal_rework import prepare, unpack
from .demo2_rework_study import load, materials, write
from .demo2_split_exception import score


def compare(left, right):
    if not left or left.keys() != right.keys():
        raise ValueError("Field comparisons require identical, nonempty paired coordinates")
    counts = {"both_pass": 0, "both_fail": 0, "gain": 0, "loss": 0}
    changes = []
    for coord in sorted(left):
        a, b = left[coord], right[coord]
        if type(a) is not bool or type(b) is not bool:
            raise ValueError("Missing field judgments cannot be counted as failures")
        outcome = ("both_pass" if a else "both_fail") if a == b else ("gain" if a else "loss")
        counts[outcome] += 1
        if a != b:
            case, variant, field, criterion = coord
            changes.append(dict(case=case, variant=variant, field=field, criterion=criterion, isolated=outcome))
    return dict(counts=counts, changes=changes)


def audit(packets, baselines):
    routes = {r: {} for r in (*baselines, "isolated")}
    for tasks in packets.values():
        for public, arm, case, variant, gold in tasks:
            cells = score({"items": public["draft"]}, public["fields"], gold)["fields"]
            for field, values in cells.items():
                for criterion in ("value", "refs"):
                    key = case, variant, field, criterion
                    if key in routes[arm]:
                        raise ValueError(f"Duplicate field judgment: {key}, {arm}")
                    routes[arm][key] = values[criterion]
    return {r: compare(routes["isolated"], routes[r]) for r in baselines}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("equal_run", "holdout_report", "new_output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    here = Path(__file__).parent
    equal = unpack(prepare(load(here / "demo2_equal_calls_cases.json"), args.equal_run))
    holdout = materials(load(here / "demo2_rework_holdout.json"), load(args.holdout_report))
    write(args.new_output, {
        "scope": "retrospective_value_and_reference_judgments_not_independent_samples",
        "equal_input": args.equal_run.name, "holdout_input": args.holdout_report.name,
        "equal_calls": audit(equal, ("full_history", "serial")),
        "holdout": audit(holdout, ("direct", "serial")),
    })


if __name__ == "__main__":
    main()
