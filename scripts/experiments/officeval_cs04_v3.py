"""CS04 formal 089 replay, preserving frozen chart packages intact."""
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
from officeval_cs_scope import scope
from officeval_hg_mutate import DATA, execute
from officeval_rg20 import fingerprint, read, write

ROOT = REPO / "outputs/officeval-cs04-20261125"
RUN_ROOT = ROOT / "runs/v3"
PARENT = ROOT / "runs/v2"
CS02R = REPO / "outputs/officeval-cs02r-20261124"
UPSTREAM = REPO / "outputs/officeval-full-20261123/upstream"
PROTOCOL = REPO / "docs/evidence/DEMO2-CS04-V3-PROTOCOL-20261125.md"
METHODS = [HERE / "officeval_cs04_v3.py", HERE / "officeval_cs_bind_action_v2.py",
           HERE / "officeval_cs_audit.py", HERE / "officeval_cs_scope.py",
           HERE / "officeval_hg_mutate.py", HERE / "officeval_rg_grade.py"]
ACTIVE = ("officeval_089", "officeval_097", "officeval_099")


def file_sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def replace_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def seed_root(manifest):
    p = Path(manifest["parent"])
    return p if p.is_absolute() else REPO / p


def actions_for(proposal):
    try:
        data = json.loads(proposal["code"])
        return data.get("actions", []) if isinstance(data, dict) else []
    except (TypeError, ValueError):
        return []


def owners_for(rows, owned):
    by_id = {row["id"]: row for row in rows}
    owners = []
    for item in owned:
        obs = by_id[item]["observed"]
        owners.append({"id": item, "observed": {k: obs[k] for k in ("candidates", "anchor_rows") if k in obs}})
    return owners


def executor_code(actions, owners, target):
    source = (HERE / "officeval_cs_bind_action_v2.py").read_text(encoding="utf-8")
    mutation = (source + "\nimport json\nedit(obj,json.loads(" + repr(json.dumps(actions, ensure_ascii=False)) +
                "),json.loads(" + repr(json.dumps(owners, ensure_ascii=False)) + "),source_dir)")
    return json.dumps({"edits": [{"target": target, "mutation": mutation}]}, ensure_ascii=False)


def audit(path):
    return finance.verify("officeval_089", DATA / "officeval_089", path)


def gate(before, after, owned, receipt, scope_result):
    old, new = {x["id"]: x for x in before}, {x["id"]: x for x in after}
    if old.keys() != new.keys():
        raise ValueError("unstable requirement inventory")
    gained = [i for i in owned if old[i]["state"] in ("wrong", "missing") and new[i]["state"] == "correct"]
    regressed = [i for i, x in old.items() if
                 (x["state"] == "correct" and new[i]["state"] != "correct") or
                 (x["state"] != "unknown" and new[i]["state"] == "unknown") or
                 (x["state"] != "unknown" and new[i]["progress"] + 1e-10 < x["progress"]) or
                 (x["state"] == "wrong" and new[i]["state"] == "missing")]
    outside = [i for i in old if i not in owned and
               (old[i]["state"], old[i]["progress"]) != (new[i]["state"], new[i]["progress"])]
    protected = all(x["protected"] for x in after)
    return dict(accepted=bool(receipt.get("saved") and protected and scope_result["ok"] and gained and
                              not regressed and not outside), newly_correct=gained, regressed=regressed,
                outside_scope=outside, protected=protected, scope=scope_result)


def preflight(manifest):
    proposals, duplicates = {}, []
    for task in ACTIVE:
        proposals[task] = {}
        for lane in ("C", "D"):
            records = []
            for path in sorted((CS02R / "traces" / task / lane).glob("proposal-*.json"),
                               key=lambda p: int(p.stem.split("-")[-1])):
                record = read(path)
                actions = actions_for(record)
                ids = [a.get("id") for a in actions if isinstance(a, dict)]
                dup = sorted({x for x in ids if ids.count(x) > 1})
                if dup:
                    duplicates.append({"task": task, "lane": lane, "proposal": path.name, "duplicate_ids": dup})
                records.append({"name": path.name, "sha256": file_sha(path), "ids": ids, "duplicates": dup})
            if len(records) != len(manifest["packages"][task]):
                raise ValueError(f"proposal count mismatch: {task}/{lane}")
            proposals[task][lane] = records
    if duplicates:
        raise ValueError("frozen survey proposal has duplicate IDs; do not choose an occurrence")
    methods = {p.name: file_sha(p) for p in [*METHODS, PROTOCOL, CS02R / "manifest.json"]}
    freeze = dict(frozen_at=datetime.now(timezone.utc).isoformat(), protocol_sha256=file_sha(PROTOCOL),
                  methods=methods, proposal_records=proposals, survey_duplicate_audit="zero duplicates",
                  v2_parent=RUN_ROOT.parent.as_posix(), v2_freeze_sha256=file_sha(PARENT / "freeze.json"),
                  calls_performed=0, score_used_for_selection=False,
                  financial_packages_preserved=True, financial_089_policy="each original package remains indivisible")
    RUN_ROOT.mkdir(parents=True)
    write(RUN_ROOT / "freeze.json", freeze)
    freeze["freeze_sha256"] = file_sha(RUN_ROOT / "freeze.json")
    write(RUN_ROOT / "manifest.json", {**manifest, "protocol": PROTOCOL.relative_to(REPO).as_posix(),
                                       "protocol_sha256": file_sha(PROTOCOL), "freeze_sha256": freeze["freeze_sha256"],
                                       "calls_performed": 0, "formal_scope": "v3; active execution: 089 only"})
    for treatment in ("atomic", "partial"):
        for lane in ("C", "D"):
            arm_dir = RUN_ROOT / treatment / lane
            (arm_dir / "grader").mkdir(parents=True, exist_ok=True)
            for task in manifest["tasks"]:
                if task in ACTIVE:
                    continue
                shutil.copytree(CS02R / lane / task, arm_dir / task)
                shutil.copyfile(CS02R / lane / "grader" / f"{task}.json", arm_dir / "grader" / f"{task}.json")
    return freeze


def run_089(manifest, lane, treatment):
    task = "officeval_089"
    current = seed_root(manifest) / manifest["seed_arms"][task] / task / "delivery"
    before = audit(current)
    initial = before
    packages = manifest["packages"][task]
    unit = manifest["contracts"][task]["units"][0]
    events = []
    proposals = sorted((CS02R / "traces" / task / lane).glob("proposal-*.json"),
                       key=lambda p: int(p.stem.split("-")[-1]))
    for i, path in enumerate(proposals):
        record = read(path)
        actions = actions_for(record)
        owned = packages[i]
        ids = [a.get("id") for a in actions if isinstance(a, dict)]
        counts = {x: ids.count(x) for x in set(ids)}
        exact = len(ids) == len(owned) and len(set(ids)) == len(ids) and set(ids) == set(owned)
        event = dict(package=i+1, owned_ids=owned, proposed_ids=ids, duplicate_ids=sorted(x for x,n in counts.items() if n>1),
                     extra_ids=[x for x in ids if x not in owned], missing_ids=[x for x in owned if x not in ids],
                     exact_id_match=exact, proposal=path.relative_to(CS02R).as_posix(),
                     proposal_sha256=file_sha(path), proposal_reused=record.get("new_response") is False,
                     transaction_unit="complete original CS02r package", accepted=False)
        candidate = RUN_ROOT / "traces" / treatment / task / lane / f"candidate-{i+1:02d}"
        candidate.mkdir(parents=True)
        try:
            receipt = execute(RUN_ROOT, task, [unit], current, candidate,
                              executor_code(actions, owners_for(initial, owned), unit["name"]))
            if receipt.get("saved"):
                after = audit(candidate)
                scope_result = scope(task, current, candidate, [next(r for r in initial if r["id"] == x) for x in owned])
            else:
                after = before
                scope_result = {"ok": False, "reasons": ["no saved modification"]}
            event.update(receipt=receipt, candidate=fingerprint(candidate), **gate(before, after, owned, receipt, scope_result))
            if event["accepted"]:
                current, before = candidate, after
        except Exception as exc:
            event.update(receipt={"saved": [], "rc": -1, "output": f"{type(exc).__name__}: {exc}"},
                         candidate=fingerprint(candidate), accepted=False, newly_correct=[], regressed=[],
                         outside_scope=[], protected=False, scope={"ok": False, "reasons": [str(exc)[:500]]})
        events.append(event)
    final = RUN_ROOT / treatment / lane / task / "delivery"
    final.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(current, final)
    write(RUN_ROOT / treatment / lane / task / "result.json",
          dict(status="submitted", files=fingerprint(final), events=events, steps=[x["proposal"] for x in events],
               treatment=treatment, historical_C=(lane == "C"), final_states=before,
               reused_v2_tasks=["officeval_097", "officeval_099"]))


def reuse_survey_results():
    for treatment in ("atomic", "partial"):
        for lane in ("C", "D"):
            arm_dir = RUN_ROOT / treatment / lane
            (arm_dir / "grader").mkdir(parents=True, exist_ok=True)
            for task in ("officeval_097", "officeval_099"):
                source = PARENT / treatment / lane / task
                dest = arm_dir / task
                shutil.copytree(source, dest)
                write(arm_dir / "grader" / f"{task}.json", {"reused_from_v2": source.as_posix(),
                      "status": read(source / "result.json")["status"], "artifact_sha256": fingerprint(dest / "delivery")})
                items = read(PARENT / "traces" / treatment / task / lane / "items.json")
                write(RUN_ROOT / "traces" / treatment / task / lane / "v2-reuse.json", items)


def main():
    manifest = read(CS02R / "manifest.json")
    if tuple(manifest["active_tasks"]) != ACTIVE or len(manifest["tasks"]) != 20:
        raise ValueError("CS02r panel changed")
    freeze = preflight(manifest)
    print("Frozen v3", freeze["freeze_sha256"], flush=True)
    for treatment in ("atomic", "partial"):
        for lane in ("C", "D"):
            run_089(manifest, lane, treatment)
            print(treatment, lane, "089 complete", flush=True)
    reuse_survey_results()
    print("v3 execution complete; zero model/API calls.", flush=True)


if __name__ == "__main__":
    main()
