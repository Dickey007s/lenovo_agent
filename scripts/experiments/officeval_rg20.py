"""Run paired requirement-guided residual repair on a frozen OfficeVal panel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
PARENT = Path("outputs/officeval-pa20-20261124-final")
DATA = Path("outputs/ov-full-data")
SYSTEM = ("Edit real Office deliverables. Your only action is submit_artifact_patch. Each mutation is the Python function BODY "
          "of mutate(obj, source_dir, target). obj is the existing editable python-docx Document, python-pptx Presentation, or "
          "openpyxl Workbook; source_dir and target are pathlib.Path objects. Modify obj in place, or return complete modified "
          "Office ZIP bytes. Inspect original local sources as necessary. Preserve correct prior work and formatting. "
          "Do not invent facts, add placeholders or merely describe the work.")


def read(p):
    return json.loads(p.read_bytes())


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    if p.exists() or tmp.exists():
        raise FileExistsError(p)
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.rename(p)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def fingerprint(folder):
    return {p.name: digest(p) for p in sorted(folder.iterdir())}


def reject_or_accept(group, before, after, saved, guided):
    b = {r["id"]: r["state"] for r in before}
    a = {r["id"]: r["state"] for r in after}
    fixed = [r["id"] for r in group if b.get(r["id"]) == "fail" and a.get(r["id"]) == "pass"]
    regress = [i for i, s in b.items() if s == "pass" and a.get(i) != "pass"]
    atomic = all(r["region"] != "document" for r in group)
    complete = all(a.get(r["id"]) == "pass" for r in group)
    return bool(saved and (not guided or (fixed and not regress and (not atomic or complete)))), fixed, regress


def ask(model, history):
    data = json.dumps(dict(model=model, history=history)).encode()
    out = subprocess.run([sys.executable, str(HERE/"officeval_patch_transport.py")],
                         input=data, capture_output=True, timeout=800)
    if out.returncode:
        raise RuntimeError("model transport: " + out.stderr.decode(errors="replace").splitlines()[-1][:170])
    return json.loads(out.stdout)


def exec_edit(req):
    cmd = ["wsl", "-d", "OfficeVal-Ubuntu-24.04", "-u", "root", "--", "python3",
           "scripts/experiments/officeval_rg20.py", "--worker", req.as_posix()]
    proc = subprocess.run(cmd, capture_output=True, timeout=300)
    if proc.returncode:
        raise RuntimeError("sandbox: " + proc.stderr.decode(errors="replace").splitlines()[-1][:500])
    return json.loads(proc.stdout)


def experiment(root):
    from officeval_rg_audit import audit, groups
    m = read(PARENT/"manifest.json")
    assert len(m["tasks"]) == len(set(m["tasks"])) == 20
    root.mkdir(parents=True, exist_ok=False)
    method = root/"method"
    method.mkdir()
    for p in [*sorted(HERE.glob("officeval_rg*.py")), HERE/"officeval_wo02_contracts.json",
              HERE/"officeval_patch_transport.py", Path("docs/evidence/DEMO2-OFFICEVAL-RG20-PROTOCOL-20261124.md")]:
        shutil.copyfile(p, method/p.name)
    assert read(HERE/"officeval_wo02_contracts.json") == m["contracts"]
    seeds, slots = {}, {}
    for k in m["tasks"]:
        d = PARENT/"PA"/k/"delivery"
        assert fingerprint(d) == read(d.parent/"result.json")["files"]
        assert fingerprint(DATA/"task_files"/k) == m["inputs"][k]
        units = m["contracts"][k]["units"]
        rows = audit(k, DATA/"task_files"/k, d, units)
        seeds[k] = rows
        slots[k] = groups(rows, units, m["contracts"][k]["kind"])
        write(root/"audit"/(k+".json"), rows)
    manifest = {k:m[k] for k in ("tasks","model","dataset_revision","inputs","image","contracts","metadata")}
    manifest.update(parent=PARENT.as_posix(), parent_sha256=digest(PARENT/"manifest.json"),
                    methods=fingerprint(method), groups={k:[[r["id"] for r in g] for g in v] for k,v in slots.items()})
    write(root/"manifest.json", manifest)
    for arm in "BSD":
        write(root/arm/"manifest.json", {**manifest, "arm":arm})
    print("Frozen packages:", {k:len(v) for k,v in slots.items()}, flush=True)

    def case(k, phase):
        a = phase
        task = root/a/k
        trace = root/"traces"/k/a
        trace.mkdir(parents=True)
        target = task/"delivery"
        base = PARENT/"PA"/k
        card = m["contracts"][k]
        units = card["units"]
        gp = slots[k]
        if a == "D" and len(gp) < 2:
            s = root/"S"/k
            shutil.copytree(s/"delivery", target)
            write(task/"after.json", read(s/"after.json"))
            write(task/"result.json", {**read(s/"result.json"), "reused":"S"})
            return
        current = base/"delivery"
        before = seeds[k]
        old = read(base/"result.json")
        common = [dict(role="system", content=SYSTEM), dict(role="user", content=
            read(DATA/"tasks"/(k+".json"))["instruction"]+"\nDeliverables: "+json.dumps(units, ensure_ascii=False)+
            "\nOriginal source observations: "+json.dumps(read(PARENT/"traces"/k/"evidence.json"), ensure_ascii=False)+
            "\nSaved draft file names: "+json.dumps(list(old["files"]), ensure_ascii=False))]
        if k.endswith("_004"):
            common.append(dict(role="user",content=json.dumps(read(Path("docs/evidence/DEMO2-OFFICEVAL-OWNERSHIP01-CARD-20261124.json"))[k]["evidence"],ensure_ascii=False)))
        history = list(common)
        if a != "D" and gp:
            for step in old["steps"]:
                prior = read(PARENT/step)
                history.append(dict(role="user",content="Your earlier mutation and its execution receipt (history only): "+
                    json.dumps({f:prior.get(f) for f in ("code","rc","output")},ensure_ascii=False)))

        def request(i, source_rows, context):
            group = gp[i]
            names = {r["target"] for r in group}
            owned = [u for u in units if u["name"] in names]
            msg = "You own these targets only: "+json.dumps(owned,ensure_ascii=False)+". "
            if a == "B":
                msg += "Continue repairing the current draft according to the original user requirements. Make a concrete correction."
            else:
                msg += ("Fix only these failed requirements, as one independently checked change. The observed positions and counts "
                        "are from the real draft; box coordinates are in native Office units. Do not blindly append a second copy. "
                        "Reconcile existing objects by their values, and do not change unrelated regions.\nAssigned: "+
                        json.dumps(group,ensure_ascii=False)+"\nAlready verified; preserve: "+
                        json.dumps([r for r in source_rows if r["state"]=="pass"],ensure_ascii=False))
            prompt = list(context) + [dict(role="user", content=msg)]
            code, use = ask(m["model"], prompt)
            return dict(code=code, usage=use, prompt_sha256=sha256(json.dumps(prompt).encode()).hexdigest())

        steps, events, errors = [], [], []
        responses = {}
        if a == "D":
            with ThreadPoolExecutor(len(gp)) as pool:
                fs = [pool.submit(request, i, before, common) for i in range(len(gp))]
                for i,f in enumerate(fs):
                    try: responses[i] = f.result()
                    except Exception as exc: responses[i] = exc
        for i,group in enumerate(gp):
            try:
                response = responses[i] if a == "D" else request(i,before,history)
                if isinstance(response,Exception): raise response
                path = trace/f"step-{i+1}.json"
                write(path, response)
                steps.append(path.relative_to(root).as_posix())
                candidate = trace/f"candidate-{i+1}"
                candidate.mkdir()
                names = {r["target"] for r in group}
                owned = [u for u in units if u["name"] in names]
                job = trace/f"request-{i+1}.json"
                write(job, dict(k=k,units=owned,current=current.as_posix(),candidate=candidate.as_posix(),code=response["code"],image=m["image"]))
                receipt = exec_edit(job)
                after = audit(k, DATA/"task_files"/k, candidate, units)
                keep,fixed,regress = reject_or_accept(group,before,after,receipt["saved"],a!="B")
                event = dict(ids=[r["id"] for r in group], accepted=keep, fixed=fixed, regressed=regress,
                             before=fingerprint(current), candidate=fingerprint(candidate), receipt=receipt)
                write(trace/f"audit-{i+1}.json", after)
                write(trace/f"event-{i+1}.json", event)
                events.append(event)
                if keep:
                    current, before = candidate, after
                history.append(dict(role="user", content="Your preceding proposed edit and actual receipt: "+
                    json.dumps(dict(code=response["code"],execution=receipt,adopted=keep),ensure_ascii=False)))
            except Exception as exc:
                errors.append(str(exc)[:600])
                print("ERROR",k,a,i,str(exc)[:220],flush=True)
        shutil.copytree(current,target)
        files = fingerprint(target)
        write(task/"after.json", before)
        write(task/"result.json", dict(status="infrastructure_error" if errors else "submitted" if files else "no_submission",
              files=files, valid=bool(files), complete=len(files)==len(units), steps=steps, events=events, errors=errors))
        print(k,a,"events",len(events),"adopted",sum(x["accepted"] for x in events),flush=True)

    with ThreadPoolExecutor(6) as pool:
        futures = [pool.submit(case,k,a) for k in m["tasks"] for a in ("B","S")]
        for f in futures: f.result()
        for f in [pool.submit(case,k,"D") for k in m["tasks"]]: f.result()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--worker",action="store_true")
    args = ap.parse_args()
    if args.worker:
        from officeval_rg_mutate import apply
        j = read(args.root)
        j.update(current=Path(j["current"]),candidate=Path(j["candidate"]))
        print(json.dumps(apply(**j)))
    else:
        experiment(args.root)
