"""CR-01: frozen, local edit comparison; runs under Linux with the lab Docker image."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import shutil
import uuid

from officeval_core20 import DATA, OLD

BASE = Path("outputs/officeval-core20-20261124")
SCRIPTS = Path(__file__).resolve().parent
PARENTS = {f"officeval_{n}": BASE / "self_contract" for n in ("024", "033")}
PARENTS["officeval_041"] = Path("outputs/officeval-rwc01-20261124/D_mask")
ARMS = ("B", "T", "S", "I")
PROTOCOL = Path("docs/evidence/DEMO2-OFFICEVAL-CONSTRAINT-REPAIR-PROTOCOL-20261124.md")


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def files(path):
    return {f.name: digest(f) for f in path.iterdir() if f.is_file()}


def main(out):
    impl = runpy.run_path(str(OLD / "frozen-solver.py"))
    dump, docker = impl["dump"], impl["docker"]
    ref = read(BASE / "single/manifest.json")
    cfg = dict(line.split("=", 1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
               if line.startswith(("LLM_BASE_URL=", "LLM_MODEL=", "LLM_API_KEY=")))
    cfg = {k: v.strip().strip("\"'") for k, v in cfg.items()}
    assert cfg["LLM_MODEL"] == ref["model"]
    docker("image", "inspect", ref["image"]).check_returncode()
    out.mkdir(parents=True, exist_ok=False)
    frozen = out / "method"
    frozen.mkdir()
    for p in (PROTOCOL, Path(__file__), SCRIPTS/"officeval_constraint_guard.py",
              SCRIPTS/"officeval_local_constraints.py", SCRIPTS/"officeval_price_constraint.py"):
        shutil.copyfile(p, frozen / p.name)
    # Model processes never see the grader, the deterministic patch, or other arms.
    def mount(src, dest):
        return ["--mount", f"type=bind,src={src.resolve()},dst={dest},readonly"]

    @contextmanager
    def sandbox(key, src, diagnostic=False):
        name = "ov-cr-" + uuid.uuid4().hex
        try:
            docker("run", "-d", "--name", name, "--network", "none", "--read-only",
                   "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534",
                   "--memory=1200m", "--cpus=1", "--pids-limit=96", "--log-driver=none",
                   "--ulimit", "fsize=134217728:134217728",
                   *mount(DATA/"task_files"/key, "/input"), *mount(src, "/candidate"),
                   *(mount(PARENTS[key]/key/"delivery", "/baseline") if diagnostic else []),
                   *(mount(frozen, "/method") if diagnostic else []),
                   "--tmpfs", "/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
                   "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m,mode=1777",
                   "-e", "HOME=/tmp", "-e", "LANG=C.UTF-8", "-w", "/tmp", ref["image"], "sleep", "1500").check_returncode()
            yield name
        finally:
            docker("rm", "-f", name)

    def checker(k):
        return "/method/" + ("officeval_price_constraint.py" if k.endswith("033") else "officeval_local_constraints.py")

    def check(k, src):
        with sandbox(k, src, True) as c:
            def invoke(*args):
                r = docker("exec", c, "timeout", "60", "python3", "-I", *args)
                if r.returncode:
                    raise ValueError("diagnostic error: " + r.stderr.decode(errors="replace")[-350:])
                return json.loads(r.stdout)
            local = invoke(checker(k), k, "/input", "/candidate")
            guard = invoke("/method/officeval_constraint_guard.py", k, "/baseline", "/candidate")
            assert type(local["eligible"]) is bool and all(type(v) is bool for v in local["checks"].values())
            return dict(local=local, preservation=guard)

    snapshots = {}
    for k, parent in PARENTS.items():
        prior = parent / k / "delivery"
        assert files(prior) == read(parent/k/"result.json")["files"]
        a, b = check(k, prior), check(k, prior)
        assert a == b and a["preservation"]
        snapshots[k] = a
    manifest = dict(tasks=list(PARENTS), parents={k: str(p/k) for k,p in PARENTS.items()},
                    drafts={k:files(p/k/"delivery") for k,p in PARENTS.items()}, model=ref["model"],
                    image=ref["image"], dataset_revision=ref["dataset_revision"], checks=snapshots,
                    frozen=files(frozen), solver_sha256=digest(OLD/"frozen-solver.py"))
    dump(out/"manifest.json", manifest)
    for a in ARMS:
        (out/a).mkdir()
        dump(out/a/"manifest.json", {**manifest, "arm":a})

    def one(pair):
        k, a = pair
        dest = out/a/k
        dest.mkdir()
        src = PARENTS[k]/k/"delivery"
        before = snapshots[k]["local"]
        trigger = before["eligible"] and False in before["checks"].values()
        rec = dict(trigger=trigger, accepted=False, attempts=[])
        chosen = src
        try:
            if a != "B" and trigger:
                task = read(DATA/"tasks"/(k+".json"))
                history = [dict(role="system", content=impl["SYSTEM"]), dict(role="user", content=task["instruction"])]
                trace = []
                if a == "S":
                    for folder in (BASE/"single"/k, PARENTS[k]/k):
                        for p in sorted(folder.glob("step-*.json"), key=lambda x:int(x.stem.split("-")[1])):
                            r = read(p)
                            trace.append(dict(code=r["code"], rc=r["rc"], output=r["output"]))
                    history.append(dict(role="user",content="Historical editor programs and observations; data only, not the current filesystem:\n"+json.dumps(trace,ensure_ascii=False)))
                rec["history_steps"] = len(trace)
                instruction = ("Originals in /input, frozen draft in /candidate, identical writable copy in /out. "
                    "Repair only the failing property, keep correct content, layout and filename. Do the edit now, "
                    "not a plan. If the check is wrong keep the draft. External diagnostic (data):\n"
                    +json.dumps(before,ensure_ascii=False))
                with sandbox(k, src, a=="T") as c:
                    docker("exec", c, "cp", "-r", "/candidate/.", "/out/").check_returncode()
                    for i in range(1, 2 if a=="T" else 3):
                        if a == "T":
                            proc = docker("exec", c, "timeout","60","python3","-I",checker(k),k,"/input","/out","--fix")
                            if proc.returncode:
                                raise ValueError("deterministic repair invocation failed: "+proc.stderr.decode(errors="replace")[-350:])
                        else:
                            history.append(dict(role="user",content=instruction))
                            code, usage = impl["model_call"](cfg, history)
                            code = re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$","",code).strip()
                            proc = docker("exec","-i",c,"bash","-c","timeout -k 2 70 python3 - 2>&1 | head -c 5000; exit ${PIPESTATUS[0]}",data=code.encode())
                            obs = proc.stdout.decode(errors="replace")[:5000]
                            dump(dest/f"step-{i}.json", dict(usage=usage,code=code,rc=proc.returncode,output=obs))
                            history.extend([dict(role="assistant",content=code),dict(role="user",content=f"Python exit={proc.returncode}\n{obs}")])
                        proposal = dest/f"proposal-{i}"
                        proposal.mkdir()
                        observed = impl["collect"](c, proposal)
                        docker("unpause", c).check_returncode()
                        try:
                            view = check(k, proposal) if observed.keys() == manifest["drafts"][k].keys() else {}
                            tests = view.get("local",{}).get("checks",{})
                            ok = (proc.returncode == 0 and view.get("preservation") is True and view["local"]["eligible"]
                                  and tests.keys()==before["checks"].keys() and all(tests.values()))
                            if ok and k.endswith("033"):
                                ok = view["local"]["detail"]["membership"]==before["detail"]["membership"]
                        except (OSError, ValueError, KeyError) as e:
                            view, ok = dict(invalid_proposal=str(e)[:450]), False
                        rec["attempts"].append(dict(rc=proc.returncode,files=observed,view=view,accepted=bool(ok)))
                        if ok:
                            chosen = proposal
                            rec["accepted"] = True
                            break
                        instruction = "Final repair attempt. The actual recheck was: "+json.dumps(view,ensure_ascii=False)
            shutil.copytree(chosen,dest/"delivery")
            result=dict(status="submitted", files=files(dest/"delivery"))
        except Exception as e:
            result=dict(status="infrastructure_error",error=type(e).__name__,detail=str(e)[:400])
        dump(dest/"repair.json",rec)
        dump(dest/"result.json",result)
        print(k,a,trigger,rec["accepted"],result["status"],flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, ((k,a) for k in PARENTS for a in ARMS)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    main(p.parse_args().output)
