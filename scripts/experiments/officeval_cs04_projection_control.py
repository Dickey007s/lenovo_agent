"""Post-hoc 097/D control: discard unowned IDs before the unchanged package transaction."""
import json
import shutil
from pathlib import Path

import officeval_cs_run as cs
from officeval_cs_record import UPSTREAM
from officeval_hg_mutate import execute
from officeval_rg_grade import grade_new
from officeval_rg20 import digest, fingerprint, read, write


def project(actions, owned):
    if not isinstance(actions, list) or any(not isinstance(a, dict) or not isinstance(a.get("id"), str)
                                             for a in actions):
        raise ValueError("malformed action list; do not infer IDs")
    keep = [a for a in actions if a["id"] in owned]
    # Missing, duplicate, malformed or otherwise invalid owned actions still go
    # through the normal native executor and can invalidate the whole package.
    return keep, [a["id"] for a in actions if a["id"] not in owned]


def main():
    task = "officeval_097"
    prev = Path("outputs/officeval-cs02r-20261124")
    out = Path("outputs/officeval-acceptance-20261125/cs04-projected-atomic-097")
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(prev / "manifest.json", out / "manifest.json")
    m = read(out / "manifest.json")
    units = m["contracts"][task]["units"]
    current = Path(m["parent"]) / m["seed_arms"][task] / task / "delivery"
    assert fingerprint(current) == m["seed_files"][task]
    before = cs.audit(task, current)
    events = []
    for n, owned in enumerate(m["packages"][task], 1):
        original = prev / "traces" / task / "D" / f"proposal-{n}.json"
        actions = json.loads(read(original)["code"])["actions"]
        keep, discarded = project(actions, owned)
        rows = [r for r in before if r["id"] in owned]
        candidate = out / f"candidate-{n}"
        candidate.mkdir()
        payload = cs.binding_payload(json.dumps({"actions": keep}), rows, units[0], repaired=True)
        rc = execute(out, task, units, current, candidate, payload)
        after = cs.audit(task, candidate)
        scoped = cs.scope(task, current, candidate, rows) if rc["saved"] else {"ok": False}
        gate = cs.gate(task, before, after, owned, rc["saved"], scoped)
        events.append(dict(package=n, owned=owned, input_actions=len(actions), dropped=discarded,
                           proposal_sha256=digest(original), receipt=rc, **gate))
        if gate["accepted"]:
            current, before = candidate, after
    folder = out / task
    shutil.copytree(current, folder / "delivery")
    result = {"status": "submitted", "files": fingerprint(folder / "delivery"), "events": events}
    write(folder / "result.json", result)
    grade = grade_new(task, result, folder, UPSTREAM)
    grade["artifact_sha256"] = result["files"]
    write(out / "grade.json", grade)
    print([(e["input_actions"], len(e["dropped"]), e["newly_correct"]) for e in events])
    print("normalized", grade["normalized"])


if __name__ == "__main__":
    main()
