"""Replay plan layers and actual worker adoption separately. No provider or route selection."""

import argparse
import hashlib
import json
from collections import Counter
from graphlib import TopologicalSorter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORTS = (
    "demo12-reliability-20260920", "demo12-handoff-20260921",
    "demo12-outcomes-20260922", "demo12-source-checks-20260922",
)


def plan_layers(units):
    by_id = {unit["unit_id"]: unit for unit in units}
    if not units or len(by_id) != len(units):
        raise ValueError("missing or duplicate plan units")
    for unit in units:
        if set(unit["depends_on"]) - by_id.keys() or not unit["input_file_refs"]:
            raise ValueError("missing dependency or source")
    dag = TopologicalSorter({key: u["depends_on"] for key, u in by_id.items()})
    dag.prepare()
    layers = []
    seen = set()
    while dag.is_active():
        ready = sorted(dag.get_ready())
        scopes = [set(by_id[key]["input_file_refs"]) for key in ready]
        unique = set.union(*scopes)
        layers.append({
            "units": ready, "unique_sources": len(unique),
            "within_layer_repeat_assignments": sum(map(len, scopes)) - len(unique),
            "sources_already_assigned_in_earlier_layers": len(unique & seen),
        })
        seen |= unique
        dag.done(*ready)
    return layers


def audit(run):
    layers = plan_layers(run["plan"]["units"])
    units = {u["unit_id"]: u for u in run["plan"]["units"]}
    # A layer and its source set identify each unit only when that pair is unique.
    labels = {uid: (index, tuple(sorted(set(units[uid]["input_file_refs"]))))
              for index, layer in enumerate(layers) for uid in layer["units"]}
    signature = None
    if len(set(labels.values())) == len(labels):
        geometry = sorted((label, sorted(labels[parent] for parent in units[uid]["depends_on"]))
                          for uid, label in labels.items())
        terms = [run["instruction"], geometry]
        signature = hashlib.sha256(json.dumps(terms, separators=(",", ":")).encode()).hexdigest()
    ledger = run["work_units"]
    by_branch = {w["branch_id"]: w["unit_id"] for w in ledger}
    wanted = {uid for layer in layers for uid in layer["units"]}
    attempts = run["worker_runs"]
    # Dynamic expansion and pre-dispatch archives need not have a one-to-one ledger.
    # Never silently attach their receipts to a similarly named plan unit.
    aligned = (len(ledger) == len(by_branch) == len(wanted)
               and set(by_branch.values()) == wanted
               and all(w["branch_id"] in by_branch for w in attempts)
               and all(set(w["approved_file_refs"]) == set(units[w["unit_id"]]["input_file_refs"])
                       and {by_branch.get(p) for p in w["depends_on"]} == set(units[w["unit_id"]]["depends_on"])
                       for w in ledger))
    for layer in layers:
        if not aligned:
            continue
        rows = [w for w in attempts if by_branch[w["branch_id"]] in layer["units"]]
        layer["recorded_attempts"] = len(rows)
        layer["units_with_adopted_return"] = len({
            by_branch[w["branch_id"]] for w in rows if w["outcome"] == "adopted" and w["output_used"]
        })
        layer["ledger_states"] = dict(sorted(Counter(
            w["state"] for w in ledger if w["unit_id"] in layer["units"]
        ).items()))
    return {
        "status_at_snapshot": run["status"], "route": run["topology_admission"]["mode"],
        "instruction_source_dependency_key": signature,
        "legacy_parallelism": run["topology_admission"]["dependency_parallelism"],
        "structural_layer_sizes": [len(layer["units"]) for layer in layers],
        "layers": layers, "ledger_join": "matched" if aligned else "not_matched",
        "ledger_units": len(ledger), "recorded_attempts": len(attempts),
        "recorded_adopted_returns": sum(w["outcome"] == "adopted" and w["output_used"] for w in attempts),
    }


def replay():
    groups = {}
    for report in REPORTS:
        files = sorted((ROOT / "docs/reports" / report / "live").glob("swarm*/snapshot.json"))
        if not files:
            raise ValueError(f"empty archive: {report}")
        for path in files:
            data = path.read_bytes()
            run = json.loads(data)
            record = {"snapshot": path.relative_to(ROOT).as_posix(), "version": run["version"],
                      "sha256": hashlib.sha256(data).hexdigest(), **audit(run)}
            groups.setdefault(run["run_id"], []).append(record)
    cases = []
    earlier = []
    for snapshots in groups.values():
        if len({r["version"] for r in snapshots}) != len(snapshots):
            raise ValueError("ambiguous same-version record")
        ordered = sorted(snapshots, key=lambda r: r["version"])
        cases.append(ordered[-1])
        earlier.extend({"superseded_by": ordered[-1]["snapshot"], **r} for r in ordered[:-1])
    return {"scope": "four historical report archives, every live/swarm*/snapshot.json; latest available version per run",
            "cases": cases, "earlier_not_counted": earlier}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new evidence file (never overwritten)")
    args = parser.parse_args()
    result = replay()
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write("\n")
