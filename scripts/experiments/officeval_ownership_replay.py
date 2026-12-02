"""Post-hoc observability check. Replay saved code, not new solutions or official scores."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import sys
import uuid

from officeval_core20 import DATA, OLD


def main(out):
    lib=runpy.run_path(str(OLD/"frozen-solver.py"))
    docker=lib["docker"]
    if out.exists():
        raise FileExistsError(out)
    units=sorted(d for root in Path("outputs").glob("officeval-ownership01-20261124-r[12]")
                 for d in root.glob("[DS]/officeval_*/unit-*")
                 if any(json.loads(p.read_bytes())["rc"]==120 for p in d.glob("step-*.json")))
    def run(d):
        root=d.parents[2]
        task=d.parent.name
        man=json.loads((root/"manifest.json").read_bytes())
        name="ov-ownership-replay-"+uuid.uuid4().hex
        log=[]
        try:
            docker("run","-d","--name",name,"--network","none","--read-only","--cap-drop=ALL",
                   "--security-opt=no-new-privileges","--user=65534:65534","--memory=1200m","--cpus=1",
                   "--pids-limit=96","--ulimit","fsize=134217728:134217728","--log-driver=none",
                   "--mount",f"type=bind,src={(DATA/'task_files'/task).resolve()},dst=/input,readonly",
                   "--tmpfs","/tmp:rw,nosuid,nodev,size=256m,mode=1777","--tmpfs","/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
                   "-e","HOME=/tmp","-e","LANG=C.UTF-8","-w","/tmp",man["image"],"sleep","900").check_returncode()
            for p in sorted(d.glob("step-*.json")):
                rec=json.loads(p.read_bytes())
                # Keep consuming after the limit so diagnostics cannot break the writer's pipe.
                proc=docker("exec","-i",name,"bash","-c",
                            "timeout -k 2 75 python3 - 2>&1 | { head -c 7000; cat >/dev/null; }; exit ${PIPESTATUS[0]}",
                            data=rec["code"].encode())
                log.append(dict(step=p.stem,old=rec["rc"],replay=proc.returncode))
            ls=docker("exec",name,"find","/out","-maxdepth","1","-type","f","-printf","%f\\n")
            ls.check_returncode()
            files=ls.stdout.decode().splitlines()
            prior=json.loads((d/"receipt.json").read_bytes())
            return dict(unit=str(d),owned=prior["owned"],old_received=prior["received"],
                        replay_received=prior["owned"] in files,files=files,steps=log)
        finally:
            docker("rm","-f",name)
    with ThreadPoolExecutor(4) as pool:
        results=list(pool.map(run,units))
    lib["dump"](out,results)


if __name__=="__main__":
    main(Path(sys.argv[1]))
