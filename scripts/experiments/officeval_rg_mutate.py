"""Execute one Office mutation on isolated private copies; never run model code on host."""

import hashlib
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import uuid

from officeval_core20 import DATA, OLD


METHOD = Path("outputs/officeval-pa20-20261124-final")
LIMITS = ("--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
          "--security-opt=no-new-privileges", "--user=65534:65534", "--memory=1200m",
          "--cpus=1", "--pids-limit=96", "--ulimit", "fsize=134217728:134217728",
          "--log-driver=none", "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m,mode=1777",
          "-e", "HOME=/tmp", "-e", "LANG=C.UTF-8", "-w", "/tmp")


def _hash(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _ro(path, target):
    return ["--mount", f"type=bind,src={path.resolve()},dst={target},readonly"]


def apply(k, units, current: Path, candidate: Path, code: str, image: str) -> dict:
    """Return byte-changed, readable owned targets. Diagnostic output is untrusted."""
    manifest = json.loads((METHOD / "manifest.json").read_bytes())
    approved = {u["name"]:u for u in manifest["contracts"][k]["units"]}
    names = [u["name"] for u in units]
    if (not names or len(names)!=len(set(names)) or not set(names)<=approved.keys()
            or image != manifest["image"] or not candidate.is_dir() or any(candidate.iterdir())):
        raise ValueError("unapproved target, image or candidate directory")
    sdk, gate = [METHOD/"method"/name for name in ("officeval_patch_sdk.py","gate.py")]
    solver = OLD/"frozen-solver.py"
    for p in (sdk,gate,solver):
        if _hash(p) != manifest["methods"][p.name]:
            raise ValueError("frozen method mismatch")
    lib = runpy.run_path(str(solver))
    docker = lib["docker"]
    original = DATA/"task_files"/k
    seeds = {}
    for f in current.iterdir():
        if f.is_symlink() or not f.is_file() or f.name not in approved:
            raise ValueError("unexpected existing delivery entry")
        shutil.copyfile(f,candidate/f.name)
        seeds[f.name] = _hash(f)
    owned = [approved[n] for n in names]
    mounts = []
    seeded = []
    for i, n in enumerate(names):
        if n in seeds:
            dest = f"/draft/seed{i}"
            mounts += _ro(current/n, dest)
            seeded.append((dest,n))
    nm = "ov-rg-" + uuid.uuid4().hex
    try:
        docker("run","-d","--name",nm,*LIMITS,*_ro(original,"/input"),*_ro(sdk,"/opt/sdk.py"),
               *mounts,"--tmpfs","/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
               image,"sleep","300").check_returncode()
        seed_code = ("import json,sys,shutil; from pathlib import Path; "
                     "[shutil.copyfile(src,Path('/out')/name) for src,name in json.loads(sys.argv[1])]")
        docker("exec",nm,"python3","-I","-c",seed_code,json.dumps(seeded)).check_returncode()
        proc = docker("exec","-i",nm,"bash","-c",
                      'timeout -k 2 75 python3 -I /opt/sdk.py "$1" 2>&1 | '
                      '{ head -c 6000; cat >/dev/null; }; exit ${PIPESTATUS[0]}',
                      "--",json.dumps(owned),data=code.encode())
        saved = []
        if proc.returncode == 0:
            with tempfile.TemporaryDirectory() as staging:
                staging = Path(staging)
                staging.chmod(0o755)
                offered = lib["collect"](nm,staging)
                # Reopen the paused snapshot independently. No model processes or
                # writable source mount share this separate verifier container.
                checked = docker("run","--rm",*LIMITS,*_ro(staging,"/out"),*_ro(gate,"/opt/gate.py"),
                                 image,"timeout","30","python3","-I","/opt/gate.py")
                checked.check_returncode()
                readable = set(json.loads(checked.stdout))
                originals = set(manifest["inputs"][k].values())
                for n in names:
                    if n in offered and n in readable and offered[n]!=seeds.get(n) and offered[n] not in originals:
                        shutil.copyfile(staging/n,candidate/n)
                        saved.append(n)
        return dict(saved=saved,rc=proc.returncode,output=proc.stdout.decode(errors="replace")[:6000])
    finally:
        docker("rm","-f",nm)
