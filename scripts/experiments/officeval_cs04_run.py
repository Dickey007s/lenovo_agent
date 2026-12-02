"""Run CS04 counterfactual transaction policies on frozen CS02r proposals."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import officeval_cs_audit as finance
import officeval_cs_survey as survey
from officeval_cs_scope import scope
from officeval_cs_bind_action_v2 import edit as native_edit
from officeval_hg_mutate import DATA, execute
from officeval_rg20 import fingerprint, read, write

PARENT = REPO / "outputs/officeval-cs02r-20261124"
ROOT = REPO / "outputs/officeval-cs04-20261125"
RUN_ROOT = ROOT / "runs/v2"
PROTOCOL = REPO / "docs/evidence/DEMO2-CS04-PROTOCOL-20261125.md"
METHOD_FILES = [
    HERE / "officeval_cs04_run.py", HERE / "officeval_cs_bind_action_v2.py",
    HERE / "officeval_cs_audit.py", HERE / "officeval_cs_survey.py",
    HERE / "officeval_cs_scope.py", HERE / "officeval_hg_mutate.py",
    HERE / "officeval_rg_grade.py",
]
ACTIVE = ("officeval_089", "officeval_097", "officeval_099")


def seed_root(manifest):
    path = Path(manifest["parent"])
    return path if path.is_absolute() else REPO / path


def json_bytes(path):
    return json.dumps(read(path), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def file_sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def replace_json(path, value):
    path = Path(path)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def audit(task, path):
    return (finance.verify if task == ACTIVE[0] else survey.verify)(task, DATA / task, path)


def flatten(rows):
    return {r["id"]: r for r in rows}


def action_owner(row):
    obs = row["observed"]
    return {"id": row["id"], "observed": {k: obs[k] for k in ("candidates", "anchor_rows") if k in obs}}


def payload(actions, owners):
    return json.dumps({"actions": actions}, ensure_ascii=False)


def binding_code(actions, owners, target):
    src = (HERE / "officeval_cs_bind_action_v2.py").read_text(encoding="utf-8")
    mutation = (src + "\nimport json\nedit(obj,json.loads(" + repr(json.dumps(actions, ensure_ascii=False)) +
                "),json.loads(" + repr(json.dumps(owners, ensure_ascii=False)) + "),source_dir)")
    return json.dumps({"edits": [{"target": target, "mutation": mutation}]}, ensure_ascii=False)


def proposal_actions(record):
    try:
        value = json.loads(record["code"])
        actions = value.get("actions") if isinstance(value, dict) else None
        return actions if isinstance(actions, list) else []
    except (TypeError, ValueError):
        return []


def commit_gate(task, before, after, unit_ids, receipt, scope_result):
    old, new = flatten(before), flatten(after)
    if old.keys() != new.keys():
        raise ValueError("unstable requirement inventory")
    protected = (all(x["protected"] for x in after) if task == ACTIVE[0]
                 else new["source_region"]["state"] == "correct")
    gained = [i for i in unit_ids if old[i]["state"] in ("wrong", "missing") and new[i]["state"] == "correct"]
    regressed = [i for i, x in old.items() if
                 (x["state"] == "correct" and new[i]["state"] != "correct") or
                 (x["state"] != "unknown" and new[i]["state"] == "unknown") or
                 (x["state"] != "unknown" and new[i]["progress"] + 1e-10 < x["progress"]) or
                 (x["state"] == "wrong" and new[i]["state"] == "missing")]
    outside = [i for i in old if i not in unit_ids and
               (old[i]["state"], old[i]["progress"]) != (new[i]["state"], new[i]["progress"])]
    accepted = bool(receipt.get("saved") and protected and scope_result["ok"] and gained and not regressed and not outside)
    return dict(accepted=accepted, newly_correct=gained, regressed=regressed, outside_scope=outside,
                protected=protected, scope=scope_result)


def groups(task, actions, owned):
    selected = [a for a in actions if isinstance(a, dict) and a.get("id") in owned]
    if task != ACTIVE[0]:
        return [[a] for a in selected]
    # Same target and anchor means one physical placement; do not independently
    # claim a safe partial commit for chart requirements sharing that drawing.
    buckets = {}
    for action in selected:
        key = (action.get("target_sheet"), action.get("anchor"))
        buckets.setdefault(key, []).append(action)
    return list(buckets.values())


def preflight():
    manifest = read(PARENT / "manifest.json")
    if manifest.get("tasks") is None or len(manifest["tasks"]) != 20 or tuple(manifest["active_tasks"]) != ACTIVE:
        raise ValueError("CS02r panel differs from frozen protocol")
    proposal_hashes, source_hashes = {}, {}
    for task in ACTIVE:
        arm_hash = {}
        for arm in ("C", "D"):
            directory = PARENT / "traces" / task / arm
            arm_hash[arm] = {}
            for path in sorted(directory.glob("proposal-*.json")):
                arm_hash[arm][path.name] = file_sha(path)
            if len(arm_hash[arm]) != len(manifest["packages"][task]):
                raise ValueError(f"missing/extra frozen proposals: {task}/{arm}")
        proposal_hashes[task] = arm_hash
        seed_arm = manifest["seed_arms"][task]
        seed = seed_root(manifest) / seed_arm / task / "delivery"
        expected = manifest["seed_files"][task]
        if fingerprint(seed) != expected:
            raise ValueError(f"seed mismatch: {task}")
        source_hashes[task] = {p.name: file_sha(p) for p in sorted((DATA / task).iterdir()) if p.is_file()}
        if source_hashes[task] != manifest["inputs"][task]:
            raise ValueError(f"source input mismatch: {task}")
    sources = [*METHOD_FILES, PROTOCOL, PARENT / "manifest.json"]
    method_hashes = {p.name: file_sha(p) for p in sources}
    freeze = dict(frozen_at=datetime.now(timezone.utc).isoformat(), parent_manifest_sha256=file_sha(PARENT / "manifest.json"),
                  protocol_sha256=file_sha(PROTOCOL), methods=method_hashes,
                  proposals=proposal_hashes, seed_delivery=source_hashes,
                  treatments=["atomic", "partial"], active_tasks=list(ACTIVE),
                  calls_performed=0, score_used_for_selection=False)
    if RUN_ROOT.exists():
        old = read(RUN_ROOT / "freeze.json")
        started = any((RUN_ROOT / "traces").rglob("event-*.json")) if (RUN_ROOT / "traces").exists() else False
        keys = ("parent_manifest_sha256", "protocol_sha256", "methods", "proposals", "seed_delivery", "active_tasks")
        if any(old.get(key) != freeze.get(key) for key in keys):
            if started:
                raise ValueError("existing execution uses a different freeze")
            replace_json(RUN_ROOT / "freeze.json", freeze)
            freeze["freeze_sha256"] = file_sha(RUN_ROOT / "freeze.json")
            replace_json(RUN_ROOT / "manifest.json", {**manifest, "protocol": "docs/evidence/DEMO2-CS04-PROTOCOL-20261125.md",
                                           "protocol_sha256": file_sha(PROTOCOL), "freeze_sha256": freeze["freeze_sha256"],
                                           "calls_performed": 0, "treatments": ["atomic", "partial"]})
        else:
            freeze = old
    else:
        RUN_ROOT.mkdir(parents=True)
        write(RUN_ROOT / "freeze.json", freeze)
        freeze["freeze_sha256"] = file_sha(RUN_ROOT / "freeze.json")
        write(RUN_ROOT / "manifest.json", {**manifest, "protocol": "docs/evidence/DEMO2-CS04-PROTOCOL-20261125.md",
                                       "protocol_sha256": file_sha(PROTOCOL), "freeze_sha256": freeze["freeze_sha256"],
                                       "calls_performed": 0, "treatments": ["atomic", "partial"]})
    for treatment in ("atomic", "partial"):
      for lane in ("C", "D"):
        (RUN_ROOT / treatment / lane).mkdir(parents=True, exist_ok=True)
        # Inactive cases preserve the exact scored CS02r bytes; active cases
        # are recomputed from their frozen seed under the counterfactual policy.
        for task in manifest["tasks"]:
            if task in ACTIVE:
                continue
            if not (RUN_ROOT / treatment / lane / task).exists():
                shutil.copytree(PARENT / lane / task, RUN_ROOT / treatment / lane / task)
            grader = RUN_ROOT / treatment / lane / "grader" / f"{task}.json"
            grader.parent.mkdir(parents=True, exist_ok=True)
            if not grader.exists():
                shutil.copyfile(PARENT / lane / "grader" / f"{task}.json", grader)
    return manifest, freeze


def execute_unit(manifest, lane, task, treatment, index, unit_actions, initial_rows, before_rows, current):
    owners = [action_owner(flatten(initial_rows)[a["id"]]) for a in unit_actions]
    contract = manifest["contracts"][task]["units"][0]
    attempt = dict(unit=[a["id"] for a in unit_actions], owned=[a["id"] for a in unit_actions],
                   source=fingerprint(current), protocol_mode=treatment)
    candidate = RUN_ROOT / "traces" / treatment / task / lane / f"candidate-{index:02d}"
    candidate.mkdir(parents=True)
    try:
        receipt = execute(RUN_ROOT, task, [contract], current, candidate, binding_code(unit_actions, owners, contract["name"]))
        if receipt.get("saved"):
            after = audit(task, candidate)
            scoped = scope(task, current, candidate, [flatten(initial_rows)[i] for i in attempt["owned"]])
        else:
            after = before_rows
            scoped = dict(ok=False, reasons=["no saved modification"])
        gate = commit_gate(task, before_rows, after, attempt["owned"], receipt, scoped)
        attempt.update(receipt=receipt, candidate=fingerprint(candidate), **gate)
        if gate["accepted"]:
            return candidate, after, attempt
        return current, before_rows, attempt
    except Exception as exc:
        attempt.update(receipt={"saved": [], "rc": -1, "output": f"{type(exc).__name__}: {exc}"},
                       candidate=fingerprint(candidate), accepted=False, newly_correct=[], regressed=[],
                       outside_scope=[], protected=False, scope={"ok": False, "reasons": [str(exc)[:400]]})
        return current, before_rows, attempt


def run_case(manifest, lane, task, treatment):
    seed_arm = manifest["seed_arms"][task]
    current = seed_root(manifest) / seed_arm / task / "delivery"
    initial = audit(task, current)
    before = initial
    package_events, item_events = [], []
    proposals = sorted((PARENT / "traces" / task / lane).glob("proposal-*.json"),
                       key=lambda p: int(p.stem.split("-")[-1]))
    all_attempts = 0
    for pidx, proposal_path in enumerate(proposals):
        frozen = read(proposal_path)
        actions = proposal_actions(frozen)
        owned = manifest["packages"][task][pidx]
        raw_ids = [a.get("id") for a in actions if isinstance(a, dict)]
        package = dict(proposal=proposal_path.relative_to(PARENT).as_posix(),
                       proposal_sha256=file_sha(proposal_path), proposal_reused=frozen.get("new_response") is False,
                       proposal_action_count=len(actions), proposal_ids=raw_ids, owned_ids=owned,
                       extraneous_ids=[i for i in raw_ids if i not in owned],
                       missing_ids=[i for i in owned if i not in raw_ids], accepted=False)
        if treatment == "atomic":
            # Submit the frozen payload exactly as received; out-of-package IDs
            # deliberately remain visible to the executor's fail-closed schema.
            owners = [action_owner(flatten(initial)[i]) for i in owned]
            contract = manifest["contracts"][task]["units"][0]
            cand = RUN_ROOT / "traces" / treatment / task / lane / f"candidate-p{pidx+1:02d}"
            cand.mkdir(parents=True)
            try:
                receipt = execute(RUN_ROOT, task, [contract], current, cand, binding_code(actions, owners, contract["name"]))
                after = audit(task, cand) if receipt.get("saved") else before
                scoped = scope(task, current, cand, [flatten(initial)[i] for i in owned]) if receipt.get("saved") else {"ok": False, "reasons": ["no saved modification"]}
                gate = commit_gate(task, before, after, owned, receipt, scoped)
                package.update(receipt=receipt, candidate=fingerprint(cand), **gate)
                if gate["accepted"]:
                    current, before = cand, after
            except Exception as exc:
                package.update(receipt={"saved": [], "rc": -1, "output": f"{type(exc).__name__}: {exc}"},
                               candidate=fingerprint(cand), accepted=False, newly_correct=[], regressed=[],
                               outside_scope=[], protected=False,
                               scope={"ok": False, "reasons": [str(exc)[:400]]})
            all_attempts += 1
        else:
            units = groups(task, actions, set(owned))
            package["unit_count"] = len(units)
            package["discarded_out_of_package_actions"] = len(actions) - sum(len(g) for g in units)
            for uidx, unit_actions in enumerate(units):
                current, before, attempt = execute_unit(manifest, lane, task, treatment,
                                                        (pidx+1)*100+uidx+1, unit_actions, initial, before, current)
                item_events.append(attempt)
                all_attempts += 1
            package["accepted"] = any(e["accepted"] for e in item_events[-len(units):]) if units else False
            package["accepted_units"] = sum(e["accepted"] for e in item_events[-len(units):]) if units else 0
            package["failed_units"] = len(units) - package["accepted_units"]
        package_events.append(package)
    final = RUN_ROOT / treatment / lane / task / "delivery"
    final.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(current, final)
    result = dict(status="submitted" if any(final.iterdir()) else "no_submission", files=fingerprint(final),
                  steps=[x["proposal"] for x in package_events], events=package_events,
                  attempts=all_attempts, treatment=treatment, historical_C=(lane == "C"),
                  final_states=before)
    write(RUN_ROOT / treatment / lane / task / "result.json", result)
    write(RUN_ROOT / "traces" / treatment / task / lane / "items.json", item_events)


def main():
    manifest, freeze = preflight()
    print("Frozen", freeze["freeze_sha256"], flush=True)
    for treatment in ("atomic", "partial"):
        for task in ACTIVE:
            for lane in ("C", "D"):
                run_case(manifest, lane, task, treatment)
                print(treatment, task, lane, "done", flush=True)
    print("Executions complete; no proposal/API calls were made.", flush=True)


if __name__ == "__main__":
    main()
