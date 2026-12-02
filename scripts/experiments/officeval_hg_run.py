"""Run frozen held-out OfficeVal arms. No judge, official grade, or reference output access."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import uuid

from officeval_hg_audit import evaluate, groups
from officeval_hg_mutate import DATA, describe, execute
from officeval_rg20 import SYSTEM, ask, fingerprint, read, write


def _json(x):
    return json.dumps(x, ensure_ascii=False)


def guard(before, after, group, saved):
    prior = {r["id"]: r for r in before}
    now = {r["id"]: r for r in after}
    if prior.keys() != now.keys():
        raise ValueError("checker identity drift")
    losses = [i for i, r in prior.items() if r["state"] != "unknown" and
              (now[i]["state"] == "unknown" or now[i]["progress"] < r["progress"] or
               (r["state"] == "pass" and now[i]["state"] != "pass"))]
    gains = [r["id"] for r in group if r["state"] == "fail"
             and now[r["id"]]["state"] != "unknown"
             and now[r["id"]]["progress"] > prior[r["id"]]["progress"]]
    structural = {r["target"] for r in after if r["id"].startswith("package.") and r["state"] == "pass"}
    return dict(accepted=bool(saved and set(saved) <= structural and gains and not losses),
                improved=gains, regressed=losses)


def case(root, m, k):
    results = {}
    units = m["contracts"][k]["units"]
    checks = m["contracts"][k]["checks"]
    inputs = DATA / k
    def audit(d):
        return evaluate(checks, units, d, inputs)
    def rel(p):
        return p.relative_to(root).as_posix()
    def outcome(a):
        task = root / a / k
        if (task / "result.json").is_file():
            r = read(task / "result.json")
            if r["status"] != "infrastructure_error" and fingerprint(task / "delivery") != r["files"]:
                raise ValueError("completed delivery no longer matches recorded hashes")
            return r
        trace = root / "traces" / k / a / uuid.uuid4().hex
        trace.mkdir(parents=True)
        steps, events, costs = [], [], []
        try:
            deps = {"F": (), "B": ("F",), "G": ("F","B"), "S": ("F",), "D": ("F",)}[a]
            if any(results[x]["status"] == "infrastructure_error" for x in deps):
                raise RuntimeError("dependency infrastructure error")
            if a == "F":
                current = trace / "empty"
                current.mkdir()
            else:
                current = root / "F" / k / "delivery"
            before = audit(current)
            gp = groups(before)
            reused = None
            if a in ("S","D") and not gp:
                reused = "F"
            elif a == "D" and len(gp) < 2:
                reused = "S"
            if reused:
                if results[reused]["status"] == "infrastructure_error":
                    raise RuntimeError("reused trajectory had an infrastructure error")
                current = root / reused / k / "delivery"
                before = audit(current)
            else:
                f0 = results.get("F")
                facts = read(root/"plans"/(k+".json"))["facts"]
                instruction = read(DATA.parent/"tasks"/(k+".json"))["instruction"]
                common = [dict(role="system",content=SYSTEM),dict(role="user",content=
                          instruction+"\nDeliverables: "+_json(units)+"\nOriginal source observations: "+_json(facts))]
                history = list(common)
                if a in ("B","S"):
                    for step in f0["steps"]:
                        t = read(root/step)
                        history.append(dict(role="user",content="Your earlier proposed edit and execution receipt: "+
                                            _json({key:t[key] for key in ("code","receipt")})))
                jobs = gp if a in ("S","D") else [[r for r in before if r["state"] == "fail"]]
                def propose(i, group, context, observations, baseline):
                    owned = (units if a in ("F","B") else
                             [u for u in units if u["name"] in {r["target"] for r in group}])
                    msg = "Owned targets: "+_json(owned)
                    if a == "F":
                        msg += "\nCreate the requested deliverables from the available source materials."
                    elif a == "B":
                        msg += "\nReview the actual draft against the original request and revise it to improve it."
                    else:
                        msg += "\nRepair only these assigned failures: "+_json(group)
                        msg += "\nPreserve verified properties: "+_json([r for r in baseline if r["state"]=="pass"])
                    if observations is not None:
                        msg += "\nCurrent file observations: "+_json(observations)
                    prompt = context + [dict(role="user",content=msg)]
                    write(trace/f"prompt-{i}.json",prompt)
                    code,usage = ask(m["model"],prompt)
                    rec = dict(owned=owned,code=code,usage=usage,prompt_sha256=sha256(_json(prompt).encode()).hexdigest())
                    write(trace/f"proposal-{i}.json",rec)
                    return rec
                shared = describe(inputs,current)["delivery"] if a in ("B","D") else None
                parallel = {}
                if a == "D":
                    with ThreadPoolExecutor(max_workers=min(len(jobs),6)) as pool:
                        parallel = {i:pool.submit(propose,i,g,common,shared,before) for i,g in enumerate(jobs)}
                for i,g in enumerate(jobs):
                    if a == "G":
                        b = read(root/results["B"]["steps"][0])
                        cand = root/b["candidate"]
                        if fingerprint(cand) != b["candidate_files"]:
                            raise ValueError("B candidate no longer matches its receipt")
                        receipt = b["receipt"]
                        prop = dict(code=b["code"],usage=None,replay=results["B"]["steps"][0])
                    else:
                        obs = describe(inputs,current)["delivery"] if a == "S" else shared
                        prop = parallel[i].result() if a == "D" else propose(i,g,history,obs,before)
                        costs.append(prop["usage"])
                        cand = trace/f"candidate-{i}"
                        cand.mkdir()
                        receipt = execute(root,k,prop["owned"],current,cand,prop["code"])
                    after = audit(cand)
                    gate = guard(before,after,g,receipt["saved"])
                    if a in ("F","B"):
                        gate = dict(accepted=bool(receipt["saved"]), criterion="frozen structure gate only")
                    event = dict(**prop,group=[r["id"] for r in g],receipt=receipt,source_files=fingerprint(current),
                                 candidate=rel(cand),candidate_files=fingerprint(cand),before=before,after=after,**gate)
                    step = trace/f"step-{i}.json"
                    write(step,event)
                    steps.append(rel(step))
                    events.append({key:event[key] for key in ("group","accepted","candidate_files")})
                    if gate["accepted"]:
                        current,before = cand,after
                    history.append(dict(role="user",content="Your previous edit and actual receipt: "+
                                        _json(dict(code=prop["code"],receipt=receipt,adopted=gate["accepted"]))))
            final = task/"delivery"
            # Incomplete runs retain immutable traces; only publish a complete delivery.
            if final.exists():
                if fingerprint(final) != fingerprint(current):
                    raise RuntimeError("orphaned published delivery differs; refusing overwrite")
            else:
                shutil.copytree(current,final)
            files = fingerprint(final)
            r = dict(status="submitted" if files else "no_submission",files=files,steps=steps,events=events,
                     errors=[],usage=costs,reused=reused,after=before,business_completion="not_established",
                     complete_package=set(files)=={u["name"] for u in units})
        except Exception as exc:
            r = dict(status="infrastructure_error",files={},steps=steps,events=events,usage=costs,
                     errors=[f"{type(exc).__name__}: {exc}"[:800]],trace=rel(trace),business_completion="not_established")
        write(task/"result.json",r)
        return r
    for a in ("F","B","G","S","D"):
        results[a] = outcome(a)
        print(k,a,results[a]["status"],flush=True)


def run(root, workers=3):
    root = Path(root).resolve(strict=True)
    m = read(root/"manifest.json")
    for a in ("F","B","G","S","D"):
        path = root/a/"manifest.json"
        arm_manifest = {**m,"arm":a}
        if path.exists():
            if read(path) != arm_manifest:
                raise ValueError("arm manifest changed")
        else:
            write(path,arm_manifest)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        fs = {k:pool.submit(case,root,m,k) for k in m["tasks"]}
        failures = []
        for k, f in fs.items():
            try:
                f.result()
            except Exception as exc:
                failures.append(f"{k}: {exc}")
        if failures:
            raise RuntimeError("; ".join(failures))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--workers",type=int,default=3)
    args = ap.parse_args()
    run(args.root,args.workers)
