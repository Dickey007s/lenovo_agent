"""WO-02: delivery checkpoints and resource ownership, evaluated as separate contrasts."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from threading import BoundedSemaphore
import uuid

from officeval_contract_agent import GATE
from officeval_core20 import DATA, OLD

HERE=Path(__file__).resolve().parent
DOC=Path("docs/evidence")
ARMS=("B","S","R","D")
LIMIT=BoundedSemaphore(8)


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def select(attempts,guided):
    if not guided:
        return attempts[-1]
    # Only comparable coverage can supersede a prior checkpoint; no mixing coupled versions.
    best=attempts[0]
    for cur in attempts[1:]:
        if set(cur[1])>=set(best[1]):
            best=cur
    return best


def main(root, prior=None, patch=False, resume_patch=False):
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    fs=OLD/"frozen-solver.py"
    old=read(OLD/"manifest.json")
    assert digest(fs)==old["harness_sha256"] and cfg["LLM_MODEL"]==old["model"]
    lib=runpy.run_path(str(fs))
    docker,dump=lib["docker"],lib["dump"]
    docker("image","inspect",old["image"]).check_returncode()
    contracts_file=HERE/"officeval_wo02_contracts.json"
    cards=read(contracts_file)
    tasks=sorted(cards)
    assert len(tasks)==20
    dataset={k:read(DATA/"tasks"/(k+".json")) for k in tasks}
    inhash={k:{p.name:digest(p) for p in (DATA/"task_files"/k).iterdir() if p.is_file()} for k in tasks}
    for k,c in cards.items():
        names=[u["name"] for u in c["units"]]
        assert len(names)==len(set(names)) and all(Path(n).name==n for n in names)
        assert all(not u["base"] or u["base"] in inhash[k] for u in c["units"])
    card0=DOC/"DEMO2-OFFICEVAL-OWNERSHIP01-CARD-20261124.json"
    imagecard=read(card0)["officeval_004"]["evidence"]
    assert all("sha256" not in row or inhash["officeval_004"][row["file"]]==row["sha256"] for row in imagecard)
    root.mkdir(parents=True,exist_ok=False)
    frozen=root/"method"
    frozen.mkdir()
    for p in (Path(__file__),contracts_file,fs,HERE/"officeval_wo02_edit.py",HERE/"officeval_wo02_inspect.py",
              card0,DOC/"DEMO2-OFFICEVAL-WO02-PROTOCOL-20261124.md",DOC/"DEMO2-OFFICEVAL-WO02-PANEL-20261124.md"):
        shutil.copyfile(p,frozen/p.name)
    if prior:
        shutil.copyfile(HERE/"officeval_host_transport.py",frozen/"officeval_host_transport.py")
    if patch:
        for p in (HERE/"officeval_patch_sdk.py",HERE/"officeval_patch_transport.py",DOC/"DEMO2-OFFICEVAL-PATCH20-PROTOCOL-20261124.md"):
            shutil.copyfile(p,frozen/p.name)
    (frozen/"gate.py").write_text(GATE,encoding="utf8")
    manifest=dict(tasks=tasks,contracts=cards,metadata=[{f:dataset[k][f] for f in ("id","domain","operation_intent","human_labor_time","task_price_proxy")} for k in tasks],
        model=old["model"],image=old["image"],inputs=inhash,methods={p.name:digest(p) for p in frozen.iterdir()},
        dataset_revision=read(Path("outputs/officeval-core20-20261124/single/manifest.json"))["dataset_revision"])
    if prior:
        original=read(prior/"manifest.json")
        for field in ("contracts","tasks","inputs","image","model"):
            assert manifest[field]==original[field]
        for name,h in original["methods"].items():
            if name!=Path(__file__).name:assert manifest["methods"][name]==h
        manifest["recovery_parent"]=prior.as_posix()
        manifest["transport"]="host TLS for new requests; frozen model_call; restart incomplete task-arm only"
        if patch:
            manifest["transport"]="host TLS; forced submit_artifact_patch; same model, max tokens and thinking mode"
            manifest["design"]=("transport recovery of failed PA/PAD arms only" if resume_patch else
                                "new PA/PAD generations; only original evidence shared with WO-02")
    dump(root/"manifest.json",manifest)
    trial_arms=("PA","PAD") if patch else ARMS
    for a in trial_arms:
        (root/a).mkdir()
        dump(root/a/"manifest.json",{**manifest,"arm":a})
    def mount(p,dest):
        return ["--mount",f"type=bind,src={p.resolve()},dst={dest},readonly"]

    @contextmanager
    def container(k,mounted=None):
        nm="ov-wo02-"+uuid.uuid4().hex
        try:
            docker("run","-d","--name",nm,"--network","none","--read-only","--cap-drop=ALL",
                "--security-opt=no-new-privileges","--user=65534:65534","--memory=1200m","--cpus=1",
                "--pids-limit=96","--ulimit","fsize=134217728:134217728","--log-driver=none",
                *mount(DATA/"task_files"/k,"/input"),*(mount(mounted,"/opt/adapter.py") if mounted else []),
                "--tmpfs","/tmp:rw,nosuid,nodev,size=256m,mode=1777","--tmpfs","/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
                "-e","HOME=/tmp","-e","LANG=C.UTF-8","-w","/tmp",old["image"],"sleep","1800").check_returncode()
            yield nm
        finally:
            docker("rm","-f",nm)

    def family(k):
        card=cards[k]
        units=card["units"]
        byfile=card["kind"]=="independent"
        groups=[[u] for u in units] if byfile else [units]
        common=root/"traces"/k
        common.mkdir(parents=True)
        try:
            if prior and (prior/"traces"/k/"evidence.json").exists():
                evidence=read(prior/"traces"/k/"evidence.json")
            else:
                with container(k,frozen/"officeval_wo02_inspect.py") as nm:
                    p=docker("exec",nm,"python3","-I","/opt/adapter.py")
                    p.check_returncode()
                    evidence=json.loads(p.stdout)
            dump(common/"evidence.json",evidence)
            evidence_error=None
        except Exception as e:
            evidence_error=type(e).__name__+": "+str(e)[:230]
            evidence={}
        def writer(a,idx,group,inherited):
            guided=a!="B"
            dest=common/a/f"unit-{idx+1}"
            dest.mkdir(parents=True)
            steps=[];events=[]; candidates=[]
            initial=[dict(role="system",content=lib["SYSTEM"]),dict(role="user",content=
                dataset[k]["instruction"]+"\nAll requested deliverables: "+json.dumps(units,ensure_ascii=False)+
                "\nShared original-file observations (data): "+json.dumps(evidence,ensure_ascii=False)+
                ("\nReferences transcribed from the original images: "+json.dumps(imagecard,ensure_ascii=False) if k=="officeval_004" else ""))]
            hist=[*initial,*inherited]
            if patch:
                hist[0]=dict(role="system",content="Complete the user's Office task on real files. Your only action is submit_artifact_patch. "
                             "Each mutation is a Python function BODY, not an exploratory script or a function definition. obj is the open editable "
                             "DOCX Document, PPTX Presentation, or XLSX Workbook of this target. source_dir and target are pathlib.Path objects. "
                             "Modify obj in place; the runtime compares before/after and saves it. For advanced OOXML edits you may return complete "
                             "modified package bytes instead. Use only local files. Do not make up missing information, insert placeholders, or fake signatures.")
            start=len(hist)
            cjson=json.dumps(group,ensure_ascii=False)
            hist.append(dict(role="user",content="Fresh filesystem. You own ONLY the following output names; preserve originals. "+cjson))
            try:
                with container(k,frozen/"officeval_patch_sdk.py" if patch else frozen/"officeval_wo02_edit.py" if guided else None) as nm:
                    for i in (1,2):
                        msg=("Write the requested deliverable(s) to /out now; inspect real input where necessary." if i==1 else
                             "Final opportunity: check, correct and deliver the requested file(s) now. No further turn.")
                        if guided:
                            msg+=(" First implement a meaningful requested edit for every missing file. Preserve existing progress. "
                                  "For in-memory edits use obj=working('exact owned output name'). It loads your saved file or the real source as "
                                  "python-docx Document, python-pptx Presentation or openpyxl Workbook. Mutate the object now; the harness saves it "
                                  "on successful return only if its content changed. Direct creation or OOXML/other tools under /out also work. "
                                  "Do not print a plan, copy an unchanged file or invent missing content.")
                        if patch:
                            msg=("Submit a concrete mutation for EACH owned file now, implementing the most important requested changes. "
                                 "The runner opens and saves the actual Office file for you. Include target and executable function body. "
                                 "Use the common observations or inspect further inside your mutation. Do not merely print, describe or list files."
                                 if i==1 else "Use the receipt and your remaining action to complete missing files or improve the actual prior edit. "
                                 "Mutate the current objects, not your description of the edits. No further turn.")
                        hist.append(dict(role="user",content=msg))
                        with LIMIT:
                            if prior:
                                win=subprocess.run(["/mnt/g/DevelopTools/Miniforge/python.exe","scripts/experiments/"+("officeval_patch_transport.py" if patch else "officeval_host_transport.py")],
                                    input=json.dumps(dict(model=cfg["LLM_MODEL"],history=hist)).encode(),capture_output=True,timeout=800)
                                if win.returncode:raise RuntimeError("host transport: "+win.stderr.decode(errors="replace").splitlines()[-1][:180])
                                code,usage=json.loads(win.stdout)
                            else:
                                code,usage=lib["model_call"](cfg,hist)
                        code=re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$","",code).strip()
                        cmd=("python3 -I /opt/adapter.py \"$1\"" if guided else "python3 -")
                        proc=docker("exec","-i",nm,"bash","-c","timeout -k 2 75 "+cmd+" 2>&1 | { head -c 6000; cat >/dev/null; }; exit ${PIPESTATUS[0]}","--",cjson,data=code.encode())
                        obs=proc.stdout.decode(errors="replace")
                        path=dest/f"step-{i}.json"
                        dump(path,dict(code=code,usage=usage,rc=proc.returncode,output=obs))
                        steps.append(path.relative_to(root).as_posix())
                        gate=docker("exec","-i",nm,"timeout","30","python3","-I","-",data=GATE.encode())
                        gate.check_returncode()
                        readable=set(json.loads(gate.stdout))
                        snap=dest/f"candidate-{i}"
                        snap.mkdir()
                        offered=lib["collect"](nm,snap)
                        docker("unpause",nm).check_returncode()
                        wanted={u["name"] for u in group}
                        valid={n:h for n,h in offered.items() if n in wanted & readable and h not in inhash[k].values()}
                        event=dict(try_no=i,owned=sorted(wanted),offered=offered,readable=sorted(readable),accepted=valid)
                        candidates.append((i,valid,snap))
                        events.append(event)
                        cid=f"pkg{idx}step{i}"
                        hist.extend([dict(role="assistant",content=None,tool_calls=[dict(id=cid,type="function",function=dict(
                            name="submit_artifact_patch" if patch else "execute_python",arguments=code if patch else json.dumps(dict(code=code))))]), dict(role="tool",tool_call_id=cid,
                            content=f"Python exit={proc.returncode}\n"+obs)])
                        if guided:
                            hist.append(dict(role="user",content="Actual changed, structurally readable files received: "+json.dumps(sorted(valid),ensure_ascii=False)
                                +". Still missing: "+json.dumps(sorted(wanted-valid.keys()),ensure_ascii=False)+". This is NOT a task-quality score."))
                    chosen,valid,snap=select(candidates,guided)
                    hist.append(dict(role="user",content="Package ended. Submitted file names: "+json.dumps(sorted(valid),ensure_ascii=False)))
                return steps,events,{n:(snap/n,h) for n,h in valid.items()},hist[start:],None
            except Exception as e:
                return steps,events,{},[],type(e).__name__+": "+str(e)[:250]

        def arm(a):
            target=root/a/k
            if prior and (not patch or resume_patch) and read(prior/a/k/"result.json")["status"]!="infrastructure_error":
                src=prior/a/k
                r=read(src/"result.json")
                shutil.copytree(src,target)
                for n,h in r["files"].items():assert digest(target/"delivery"/n)==h
                trace=prior/"traces"/k/a
                if trace.exists():shutil.copytree(trace,common/a)
                dump(target/"reuse-parent.json",dict(parent=str(src),result_sha256=digest(src/"result.json")))
                return
            target.mkdir()
            deliver=target/"delivery"
            deliver.mkdir()
            steps=[];events=[];errors=[];fs={}
            if evidence_error:
                errors=[evidence_error]
            elif a in ("R","D","PAD") and not byfile:
                owner="PA" if patch else "S"
                src=root/owner/k
                old_result=read(src/"result.json")
                for n,h in old_result["files"].items():
                    shutil.copyfile(src/"delivery"/n,deliver/n)
                    assert digest(deliver/n)==h
                dump(target/"result.json",{**old_result,"reused":owner})
                return
            else:
                if a in ("D","PAD"):
                    with ThreadPoolExecutor(len(groups)) as pool:
                        trials=list(pool.map(lambda pair:writer(a,pair[0],pair[1],[]),enumerate(groups)))
                else:
                    trials=[];history=[]
                    for j,g in enumerate(groups):
                        t=writer(a,j,g,history if a in ("S","B","PA") else [])
                        trials.append(t);history.extend(t[3])
                for s,es,chosen,_,err in trials:
                    steps.extend(s);events.extend(es)
                    if err:errors.append(err)
                    for n,(p,h) in chosen.items():
                        assert n not in fs
                        shutil.copyfile(p,deliver/n)
                        assert digest(deliver/n)==h
                        fs[n]=h
            complete=set(fs)=={u["name"] for u in units}
            status="infrastructure_error" if errors else ("submitted" if fs else "no_submission")
            dump(target/"result.json",dict(status=status,files=fs,valid=complete and not errors,complete=complete,steps=steps,events=events,errors=errors))
            print(k,a,status,len(fs),flush=True)
        for a in trial_arms:arm(a)
    # Each sandbox is ephemeral. Bound both model concurrency and task-level fan-out.
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(family,tasks))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None,"--patch" in sys.argv[3:],"--resume-patch" in sys.argv[3:])
