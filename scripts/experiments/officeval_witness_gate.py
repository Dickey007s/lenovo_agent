"""Exploratory paired ablation: identical proposed edits, with vs without witness replay."""
import argparse
import concurrent.futures
import hashlib
import json
import re
import runpy
import shutil
import uuid
from pathlib import Path

from officeval_core20 import DATA, OLD
from officeval_contract_agent import GATE

PROBE = """You are an independent source auditor for this real office request. Original inputs
are under /input and the current deliverable files under /candidate. Your sole job is to
return a self-contained executable Python regression test, not a repair. It will be
run unchanged on two versions. Check one to six material, instruction-specific properties.
Compute expected facts from the actual input, and observe actual facts from /candidate,
using Python libraries to open both. Do not test filenames alone, fabricate constants,
consult an external evaluator, write files, rely on current time or random numbers, or
use the identity of the version. Simple checks you can actually execute are best.
Always print one JSON object only, mapping stable meaningful check names to JSON booleans;
skip a check you cannot implement. True means condition satisfied. Empty {} is allowed."""
FIX = """You are the original delivery editor. /candidate holds the prior files, and /out
already holds a writable copy. Improve the actual requested artifact based on the
attached failing diagnostic. Check the original task and original inputs for yourself,
because a reviewer may be wrong. Preserve correct content and format. Do not modify the
test, spoof its output, or replace the deliverable with a note. Write the revision now."""


def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--grounded",action="store_true",help="Reuse prior scout call, then compile its observed schema into a replayable test.")
    p.add_argument("--carry-editor",action="store_true",help="Reuse the grounded observations and allow the editor to continue from its own concrete first inspection.")
    args=p.parse_args()
    parent=args.root/"self_contract"
    man=json.loads((parent/"manifest.json").read_text())
    impl=runpy.run_path(str(OLD/"frozen-solver.py"))
    docker,dump=impl["docker"],impl["dump"]
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    assert cfg["LLM_MODEL"]==man["model"]
    if args.carry_editor and not args.grounded:
        p.error("--carry-editor requires --grounded")
    suffix="_carried" if args.carry_editor else "_grounded" if args.grounded else ""
    roots=[args.root/(x+suffix) for x in ("repair_proposal","witness_gate")]
    for r in roots:
        r.mkdir(exist_ok=False)
        dump(r/"manifest.json",{**man,"arm":r.name,"parent":"self_contract","cap":18 if args.carry_editor else 17 if args.grounded else 16,
             "incremental_calls_on_no_submission":0,"incremental_calls_on_submission":"one reviewer plus at most one editor; grounded variant can compile one additional probe from first observed output; carried variant adds one continuing editor call on prior failing probes",
             "shared_trajectory":True,"method_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    def one(key):
        folders=[r/key for r in roots]
        for f in folders:
            (f/"delivery").mkdir(parents=True)
        log=folders[0]
        prior=parent/key/"delivery"
        result=json.loads((parent/key/"result.json").read_text())
        names=[]
        def sandbox(candidate):
            n="ov-proof-"+uuid.uuid4().hex
            names.append(n)
            docker("run","-d","--name",n,"--network","none","--read-only","--cap-drop=ALL",
                "--security-opt=no-new-privileges","--user=65534:65534","--memory=1200m","--cpus=1",
                "--pids-limit=96","--log-driver=none","--ulimit","fsize=134217728:134217728",
                "--mount",f"type=bind,src={(DATA/'task_files'/key).resolve()},dst=/input,readonly",
                "--mount",f"type=bind,src={candidate.resolve()},dst=/candidate,readonly",
                "--tmpfs","/tmp:rw,nosuid,nodev,size=256m,mode=1777","--tmpfs","/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
                "-e","HOME=/tmp","-e","LANG=C.UTF-8","-w","/tmp",man["image"],"sleep","1200").check_returncode()
            return n
        def run(n,code):
            proc=docker("exec","-i",n,"bash","-c","timeout -k 2 60 python3 -I - 2>&1 | head -c 4000; exit ${PIPESTATUS[0]}",data=code.encode())
            return proc.returncode,proc.stdout.decode(errors="replace")
        def observe(n,code):
            rc,s=run(n,code)
            try:
                d=json.loads(s) if rc==0 else None
                return d if isinstance(d,dict) and 0<len(d)<=6 and all(type(v) is bool for v in d.values()) else {}
            except ValueError:
                return {}
        def export(f,src,files,why):
            for k in files:
                shutil.copyfile(src/k,f/"delivery"/k)
            dump(f/"result.json",dict(status="submitted" if files else "no_submission",files=files,decision=why))
        try:
            assert result["status"] in ("submitted","no_submission")
            files=result["files"]
            selected=[(prior,files,"retain")] * 2
            record=dict(trigger=bool(files),before={},after={},proposed=False,accepted=False)
            if files:
                task=json.loads((DATA/"tasks"/(key+".json")).read_text())
                user=task["instruction"]+"\nSources: "+json.dumps([v["dest"] for v in task["origin_files"]],ensure_ascii=False)+"\nPrior deliverables: "+json.dumps(list(files),ensure_ascii=False)
                def call(role,n,detail):
                    code,usage=impl["model_call"](cfg,[dict(role="system",content=impl["SYSTEM"]+"\n"+role),dict(role="user",content=user+detail)])
                    code=re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$","",code).strip()
                    dump(log/f"step-{n}.json",dict(code=code,usage=usage))
                    return code
                if args.grounded:
                    cached=args.root/"repair_proposal"/key/"step-1.json"
                    code=json.loads(cached.read_text())["code"]
                    record["cached_scout_sha256"]=hashlib.sha256(cached.read_bytes()).hexdigest()
                else:
                    code=call(PROBE,1,"")
                probe_env=sandbox(prior)
                before=observe(probe_env,code)
                scout_output=""
                if not before and args.grounded:
                    rc,scout_output=run(probe_env,code)
                    evidence="\nFirst exploration already ran; here is its real code and output:\n"+code[:3000]+"\n"+scout_output
                    code=(json.loads((args.root/"repair_proposal_grounded"/key/"step-2.json").read_text())["code"] if args.carry_editor else
                          call(PROBE,2,evidence+"\nFinal reviewer turn. Write the actual executable source-vs-delivery comparison now. The last stdout line must be the JSON checks, not an exploratory listing. Print nothing else."))
                    before=observe(probe_env,code)
                record["before"]=before
                if False in before.values():
                    writer=sandbox(prior)
                    docker("exec",writer,"cp","-r","/candidate/.","/out/").check_returncode()
                    instructions="\nSource observation:\n"+scout_output+"\nReviewer program and results:\n"+code[:10000]+"\n"+json.dumps(before,ensure_ascii=False)
                    if args.carry_editor:
                        cached=args.root/"repair_proposal_grounded"/key
                        edit=json.loads((cached/"step-3.json").read_text())["code"]
                        edit_rc,obs=run(writer,edit)
                        receipt=dict(id="call_editor_first",type="function",function=dict(name="execute_python",arguments=json.dumps(dict(code=edit))))
                        next_edit,usage=impl["model_call"](cfg,[dict(role="system",content=impl["SYSTEM"]+"\n"+FIX),dict(role="user",content=user+instructions),
                            dict(role="assistant",content=None,tool_calls=[receipt]),dict(role="tool",tool_call_id=receipt["id"],content=f"exit={edit_rc}\n{obs}"),
                            dict(role="user",content="Now implement the actual revision in /out in this final turn. Keep the original artifact if the reviewer misunderstood the instruction.")])
                        edit=re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$","",next_edit).strip()
                        dump(log/"step-4.json",dict(code=edit,usage=usage))
                    else:
                        edit=call(FIX,3 if args.grounded else 2,instructions)
                    record["edit_rc"],record["edit_output"]=run(writer,edit)
                    rc,s=run(writer,GATE)
                    cand=log/"candidate"
                    cand.mkdir()
                    proposed=impl["collect"](writer,cand)
                    if rc==0 and set(files)<=set(json.loads(s)) and proposed!=files:
                        record["proposed"]=True
                        after=observe(sandbox(cand),code)
                        record["after"]=after
                        selected[0]=(cand,proposed,"adopt_structurally_readable_proposal")
                        if before.keys()==after.keys() and all(not v or after[k] for k,v in before.items()) and any(not v and after[k] for k,v in before.items()):
                            record["accepted"]=True
                            selected[1]=(cand,proposed,"witness_improved_no_observed_regression")
            dump(log/"witness.json",record)
            for f,choice in zip(folders,selected):
                export(f,*choice)
        except Exception as exc:
            for f in folders:
                if not (f/"result.json").exists():
                    dump(f/"result.json",dict(status="infrastructure_error",error=type(exc).__name__,detail=str(exc)[:200]))
        finally:
            for n in names:
                docker("rm","-f",n)
        print(key,flush=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        list(pool.map(one,man["tasks"]))

if __name__=="__main__":
    main()
