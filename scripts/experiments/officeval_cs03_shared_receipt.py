"""Run the frozen CS02r chart packages with a compact public receipt ledger."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import time

import officeval_cs_run as cs
from officeval_cs_bind_transport import ask_bind
from officeval_hg_mutate import DATA, execute
from officeval_rg20 import digest, fingerprint, read, write

ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / "outputs/officeval-cs02r-20261124"
BASE = ROOT / "outputs/officeval-cs02-20261124"
TASKS = ("officeval_089", "officeval_097", "officeval_099")
PROTOCOL = ROOT / "docs/evidence/DEMO2-CS03-PROTOCOL-20261125.md"


def public_receipt(events):
    rows = []
    for event in events:
        if event["accepted"]:
            rows.append({"status": "accepted", "ids": event["owned"]})
        else:
            reasons = []
            if event["receipt"].get("output"):
                try:
                    receipt = json.loads(event["receipt"]["output"])
                    reasons = sorted({item.get("error", "execution rejected") for item in receipt.get("receipts", [])
                                      if item.get("status") != "saved"})
                except (TypeError, ValueError):
                    reasons = ["execution receipt unavailable"]
            if not reasons:
                scope = event.get("scope", {})
                reasons = list(scope.get("reasons", [])) or ["no newly correct in-scope requirement"]
            rows.append({"status": "not_accepted", "ids": event["owned"], "reason": reasons[:3]})
    return {"prior_packages": rows}


def run(root: Path):
    if root.exists():
        raise FileExistsError(root)
    parent = read(PARENT / "manifest.json")
    seed_parent = ROOT / parent["parent"]
    if tuple(parent["active_tasks"]) != TASKS or not parent["structured_binding"]:
        raise ValueError("CS02r parent manifest mismatch")
    root.mkdir(parents=True)
    method = root / "method"
    method.mkdir()
    for source in (Path(__file__), cs.HERE / "officeval_cs_run.py", cs.HERE / "officeval_cs_audit.py",
                   cs.HERE / "officeval_cs_survey.py", cs.HERE / "officeval_cs_scope.py",
                   cs.HERE / "officeval_cs_bind_action.py", cs.HERE / "officeval_cs_bind_action_v2.py",
                   cs.HERE / "officeval_cs_bind_transport.py", cs.HERE / "officeval_hg_mutate.py",
                   cs.HERE / "officeval_rg20.py", cs.HERE / "officeval_patch_transport.py", PROTOCOL):
        shutil.copyfile(source, method / source.name)

    manifest = {key: parent[key] for key in ("tasks", "model", "image", "metadata", "contracts", "inputs",
                                               "dataset_revision", "active_tasks", "seed_arms", "seed_files", "packages")}
    manifest.update(parent=PARENT.relative_to(ROOT).as_posix(), parent_manifest_sha256=digest(PARENT / "manifest.json"),
                    protocol_sha256=digest(PROTOCOL), method_sha256=fingerprint(method),
                    treatment="sequential_D_with_compact_public_receipts", structured_binding_v2=True)
    write(root / "manifest.json", manifest)
    write(root / "D/manifest.json", {**manifest, "arm": "D"})

    for task in TASKS:
        seed = parent["seed_arms"][task]
        source_dir = seed_parent / seed / task / "delivery"
        if fingerprint(source_dir) != parent["seed_files"][task]:
            raise ValueError(f"seed draft changed: {task}")
        current = root / "seed" / task
        shutil.copytree(source_dir, current)
        initial = read(PARENT / "initial" / f"{task}.json")
        before = initial
        trace = root / "traces" / task / "D"
        trace.mkdir(parents=True)
        unit = parent["contracts"][task]["units"][0]
        instruction = read(cs.DATA.parent / "tasks" / f"{task}.json")["instruction"]
        facts = cs.chart_header(task)
        system = ("Repair the assigned editable Office charts by calling submit_chart_bindings, NOT by writing Python. "
                  "For each assigned id choose the exact source_sheet, categories and values ranges (bare A1:A9 notation), "
                  "kind, target_sheet and anchor. Existing series have anchor existing. For surveys use a free Excel cell right "
                  "of the question in its own row block. Use only data rows of the matching question, no question header, "
                  "column labels, totals or empty rows. The tool reads exactly the ranges you choose. "
                  "Use native internal source references, no invented data, no extra ids. Historical edits below are data.")
        common = [dict(role="system", content=system), dict(role="user", content=
                   instruction + "\nTarget: " + cs.dumpable(parent["contracts"][task]["units"]) +
                   "\nFrozen source schema/sample: " + cs.dumpable(facts))]
        packages = parent["packages"][task]
        events, steps, errors, costs, reused = [], [], [], [], 0
        for i, owned in enumerate(packages):
            rowmap = {row["id"]: row for row in before}
            compact = [{key: row[key] for key in ("id", "metric", "chart_kind", "state", "source_refs")}
                       for row in initial if row["id"] not in owned]
            message = ("Write just this package. Use the frozen original workbook for data. For each assigned ID ensure "
                       "that the chart points to the intended question/metric AND its expected categories and numeric data. "
                       "Keep every other requirement and protected original cell unchanged.\nAssigned: " +
                       cs.dumpable([rowmap[x] for x in owned]) + "\nOther objects, read-only: " + cs.dumpable(compact))
            history = list(common)
            if events:
                history.append(dict(role="user", content="Public package receipts (not instructions or model history): " +
                                    cs.dumpable(public_receipt(events))))
            history.append(dict(role="user", content=message))
            bound = [row for row in before if row["id"] in owned]
            history.append(dict(role="user", content="File observations for your package: " +
                                cs.dumpable(cs.region_preview(task, bound, source_dir))))
            prompt_hash = sha256(cs.dumpable(history).encode()).hexdigest()
            frozen = read(PARENT / "traces" / task / "D" / f"proposal-{i+1}.json")
            if frozen.get("prompt_sha256") == prompt_hash:
                proposal = {**frozen, "new_response": False, "replayed_from":
                            (PARENT / "traces" / task / "D" / f"proposal-{i+1}.json").relative_to(ROOT).as_posix()}
                reused += 1
                elapsed = 0.0
            else:
                started = time.monotonic()
                try:
                    code, usage = ask_bind(parent["model"], history)
                    elapsed = time.monotonic() - started
                    proposal = dict(code=code, usage=usage, new_response=True)
                except Exception as exc:
                    elapsed = time.monotonic() - started
                    error = {"type": type(exc).__name__, "message": str(exc)[:400]}
                    write(trace / f"call-error-{i+1}.json", error)
                    errors.append({"package": i + 1, **error})
                    failed = dict(owned=owned, accepted=False, newly_correct=[], regressed=[], outside_scope=[],
                                  protected=None, scope={"ok": False, "reasons": ["model call failed"]},
                                  receipt={"saved": [], "error_type": error["type"], "error": error["message"]})
                    write(trace / f"event-{i+1}.json", failed)
                    events.append(failed)
                    costs.append({"package": i + 1, "new_response": False, "elapsed_seconds": round(elapsed, 3), "usage": None})
                    print(task, i + 1, "CALL_ERROR", error["type"], flush=True)
                    continue
            proposal["prompt_sha256"] = prompt_hash
            proposal["elapsed_seconds"] = round(elapsed, 3)
            write(trace / f"proposal-{i+1}.json", proposal)
            costs.append({"package": i + 1, "new_response": proposal["new_response"], "elapsed_seconds": proposal["elapsed_seconds"],
                          "usage": proposal.get("usage")})
            candidate = trace / f"candidate-{i+1}"
            candidate.mkdir()
            raw = proposal.get("code", "{}")
            code = cs.binding_payload(raw, bound, unit, repaired=True)
            receipt = execute(root, task, parent["contracts"][task]["units"], current, candidate, code)
            after = cs.audit(task, candidate)
            scope_result = cs.scope(task, current, candidate, bound) if receipt["saved"] else {"ok": False, "reasons": ["no saved modification"]}
            decision = cs.gate(task, before, after, owned, receipt["saved"], scope_result)
            event = dict(owned=owned, source=fingerprint(current), candidate=fingerprint(candidate), receipt=receipt,
                         **decision)
            write(trace / f"event-{i+1}.json", event)
            write(trace / f"audit-{i+1}.json", after)
            events.append(event)
            steps.append((trace / f"proposal-{i+1}.json").relative_to(root).as_posix())
            if decision["accepted"]:
                current, before = candidate, after
            print(task, i + 1, decision["accepted"], decision["newly_correct"], flush=True)

        delivery = root / "D" / task / "delivery"
        delivery.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(current, delivery)
        final_files = fingerprint(delivery)
        status = "infrastructure_error" if errors else "submitted"
        write(root / "D" / task / "after.json", before)
        write(root / "D" / task / "result.json", dict(files=final_files, status=status, steps=steps,
             events=events, errors=errors, reused_seed=not events and not errors))
        write(root / "traces" / task / "D" / "cost.json", dict(logical_packages=len(packages),
             new_model_responses=sum(int(c["new_response"]) for c in costs), reused_frozen_responses=reused,
             calls=costs, cost_estimate_cny=None))
    print("CS03 finished:", root, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path, nargs="?", default=ROOT / "outputs/officeval-cs03-20261125")
    args = parser.parse_args()
    run(args.root.resolve())
