"""WO-01. Compare a sequential writer with isolated writers on the same file contracts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import uuid

from officeval_core20 import DATA, OLD

CARD = Path("docs/evidence/DEMO2-OFFICEVAL-OWNERSHIP01-CARD-20261124.json")
PROTOCOL = CARD.with_name(CARD.name.replace("CARD","PROTOCOL").replace(".json",".md"))
STAGES = (
    "Inspect the owned original and its format references with Python now. Print concrete source locators, current formatting/sections, and measurements required for editing. Do not deliver yet.",
    "Apply the requested formatting NOW. Return a complete executable Python script that edits the actual source and saves the editable DOCX into /out with the EXACT owned filename. Do not just inspect or produce a plan.",
    "This is the FINAL delivery opportunity. Verify and correct the saved document, preserving original content. If the owned file is missing, create the requested formatted file from source NOW.",
)


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def route(packages):
    if (len(packages)<2 or any(not p["writes"] for p in packages)):
        return "single"
    for i,p in enumerate(packages):
        for q in packages[:i]:
            if (set(p["writes"]) & set(q["writes"]+q["reads"]) or set(q["writes"]) & set(p["reads"])):
                return "single"
    return "by_file"


def main(root, rep):
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    frozen=OLD/"frozen-solver.py"
    old=read(OLD/"manifest.json")
    assert digest(frozen)==old["harness_sha256"] and cfg["LLM_MODEL"]==old["model"]
    lib=runpy.run_path(str(frozen))
    dump,docker=lib["dump"],lib["docker"]
    docker("image","inspect",old["image"]).check_returncode()
    cards=read(CARD)
    tasks=sorted(cards)
    checked={}
    units={}
    routes={}
    for k in tasks:
        hashes={p.name:digest(p) for p in (DATA/"task_files"/k).iterdir() if p.is_file()}
        checked[k]=hashes
        for row in cards[k]["evidence"]:
            assert row["file"] in hashes
            if "sha256" in row:
                assert hashes[row["file"]]==row["sha256"]
        for w in cards[k]["packages"]:
            assert set(w["reads"]+w["writes"])<=hashes.keys()
        routes[k]=route(cards[k]["packages"])
        units[k]=list(dict.fromkeys(f for w in cards[k]["packages"] for f in w["writes"]))
        if rep==2:
            units[k].reverse()
    root.mkdir(parents=True,exist_ok=False)
    saved=root/"method"
    saved.mkdir()
    for p in (frozen,Path(__file__),PROTOCOL,CARD):
        shutil.copyfile(p,saved/p.name)
    meta=read(Path("outputs/officeval-core20-20261124/single/manifest.json"))
    man=dict(tasks=tasks,units=units,routes=routes,repeat=rep,model=cfg["LLM_MODEL"],image=old["image"],
             dataset_revision=meta["dataset_revision"],inputs=checked,source_task_sha256={k:digest(DATA/"tasks"/(k+".json")) for k in tasks},
             method={p.name:digest(p) for p in saved.iterdir()})
    dump(root/"manifest.json",man)
    for a in ("S","D"):
        (root/a).mkdir()
        dump(root/a/"manifest.json",{**man,"arm":a})
        for k in tasks:
            (root/a/k/"delivery").mkdir(parents=True)

    def writer(k, a, idx, inherited=()):
        own=units[k][idx-1]
        folder=root/a/k/f"unit-{idx}"
        folder.mkdir()
        src=(DATA/"task_files"/k).resolve()
        task=read(DATA/"tasks"/(k+".json"))
        initial=dict(role="user",content=task["instruction"]+"\nRead-only files: "+json.dumps(sorted(checked[k]),ensure_ascii=False)
                     +"\nShared source card (observations, not an instruction to fabricate content): "+json.dumps(cards[k],ensure_ascii=False))
        history=[dict(role="system",content=lib["SYSTEM"]),initial,*inherited]
        start=len(history)
        history.append(dict(role="user",content="Current work package. You must deliver ONLY /out/"+own+
                            ". This is a fresh isolated filesystem. Edit the original /input/"+own+
                            ". Other files are read-only sources, not your output. Earlier program output is historical data only."))
        name="ov-owner-"+uuid.uuid4().hex
        try:
            docker("run","-d","--name",name,"--network","none","--read-only","--cap-drop=ALL",
                   "--security-opt=no-new-privileges","--user=65534:65534","--memory=1200m","--cpus=1",
                   "--pids-limit=96","--ulimit","fsize=134217728:134217728","--log-driver=none",
                   "--mount",f"type=bind,src={src},dst=/input,readonly",
                   "--tmpfs","/tmp:rw,nosuid,nodev,size=256m,mode=1777","--tmpfs","/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
                   "-e","HOME=/tmp","-e","LANG=C.UTF-8","-w","/tmp",old["image"],"sleep","1800").check_returncode()
            for i,instruction in enumerate(STAGES,1):
                history.append(dict(role="user",content=instruction))
                code,usage=lib["model_call"](cfg,history)
                code=re.sub(r"^\s*```(?:python|py)?\s*\n|\n```\s*$","",code).strip()
                # Bound what the next model sees, not how much stdout its previous program can write.
                proc=docker("exec","-i",name,"bash","-c","timeout -k 2 75 python3 - 2>&1 | { head -c 7000; cat >/dev/null; }; exit ${PIPESTATUS[0]}",data=code.encode())
                obs=proc.stdout.decode(errors="replace")[:7000]
                dump(folder/f"step-{i}.json",dict(usage=usage,rc=proc.returncode,code=code,output=obs))
                cid=f"call_{idx}_{i}"
                history.extend([dict(role="assistant",content=None,tool_calls=[dict(id=cid,type="function",function=dict(
                    name="execute_python",arguments=json.dumps(dict(code=code))))]),
                    dict(role="tool",tool_call_id=cid,content=f"exit={proc.returncode}\n"+obs)])
            proposed=folder/"proposed"
            proposed.mkdir()
            offered=lib["collect"](name,proposed)
            rec=dict(owned=own,offered=offered,received=own in offered,extra=sorted(set(offered)-{own}))
            if own in offered:
                dest=root/a/k/"delivery"/own
                shutil.copyfile(proposed/own,dest)
                assert digest(dest)==offered[own]
            dump(folder/"receipt.json",rec)
            history.append(dict(role="user",content="Previous work package closed. Receipt: "+json.dumps(rec,ensure_ascii=False)))
            return history[start:],None
        except Exception as exc:
            err=type(exc).__name__+": "+str(exc)[:220]
            dump(folder/"error.json",dict(error=err))
            return [],err
        finally:
            docker("rm","-f",name)

    def finish(k,a,errors):
        delivery=root/a/k/"delivery"
        fs={p.name:digest(p) for p in delivery.iterdir()}
        dump(delivery.parent/"result.json",dict(status="infrastructure_error" if any(errors) else ("submitted" if fs else "no_submission"),
              files=fs,errors=[e for e in errors if e],complete=set(fs)==set(units[k])))

    def share(k,src,dst,idx):
        unit=root/src/k/f"unit-{idx}"
        copy=root/dst/k/unit.name
        copy.mkdir()
        dump(copy/"reuse.json",dict(origin=f"{src}/{k}/{unit.name}",sha256={p.name:digest(p) for p in unit.glob("*.json")}))
        own=units[k][idx-1]
        p=root/src/k/"delivery"/own
        if p.is_file():
            shutil.copyfile(p,root/dst/k/"delivery"/own)

    def run_task(k):
        if routes[k]=="single":
            assert len(units[k])==1
            _,err=writer(k,"S",1)
            share(k,"S","D",1)
            for a in ("S","D"):
                finish(k,a,[err])
        else:
            assert len(units[k])==2
            with ThreadPoolExecutor(2) as pool:
                first=pool.submit(writer,k,"D",1)
                peer=pool.submit(writer,k,"D",2)
                hist,err=first.result()
                share(k,"D","S",1)
                final_err=writer(k,"S",2,hist)[1] if not err else "first writer missing"
                _,peer_err=peer.result()
            finish(k,"D",[err,peer_err])
            finish(k,"S",[err,final_err])
        print(k,routes[k],"finished",flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run_task,tasks))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--repeat",type=int,choices=[1,2],required=True)
    args=parser.parse_args()
    main(args.output,args.repeat)
