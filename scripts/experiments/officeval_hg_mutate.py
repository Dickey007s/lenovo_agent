"""Manifest-owned held-out Office edits and bounded static source observations."""

import argparse
import json
import os
from pathlib import Path, PureWindowsPath
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import uuid

from officeval_rg_mutate import LIMITS, _hash, _ro

HERE = Path(__file__).resolve()
REPO = next(p for p in HERE.parents if (p / "outputs/ov-full-data/task_files").is_dir())
PA = REPO / "outputs/officeval-pa20-20261124-final"
DATA = REPO / "outputs/ov-full-data/task_files"


def _methods():
    m = json.loads((PA / "manifest.json").read_bytes())
    solver = REPO / "outputs/officeval-full-20261123/whole-single-v3/frozen-solver.py"
    sdk, gate = (PA / "method" / n for n in ("officeval_patch_sdk.py", "gate.py"))
    if any(_hash(p) != m["methods"][p.name] for p in (solver, sdk, gate)):
        raise ValueError("frozen OfficeVal method mismatch")
    return m["image"], runpy.run_path(str(solver)), sdk, gate


def _path(p):
    p = Path(p).resolve(strict=True)
    if os.name != "nt":
        return str(p)
    if not re.fullmatch("[A-Za-z]:", p.drive):
        raise ValueError("expected a local drive")
    return "/mnt/" + p.drive[0].lower() + "/" + "/".join(p.parts[1:])


def _call(op, **payload):
    if os.name != "nt":
        return _worker(op, **payload)
    proc = subprocess.run(["wsl", "-d", "OfficeVal-Ubuntu-24.04", "-u", "root", "--",
                           "python3", _path(HERE), "--worker"], input=json.dumps(
                               dict(op=op, **payload)).encode(), capture_output=True, timeout=290)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace")[-700:])
    return json.loads(proc.stdout)


def execute(root: Path, k, units, current: Path, candidate: Path, code: str):
    return _call("edit", root=_path(root), k=k, units=units, current=_path(current),
                 candidate=_path(candidate), code=code)


def describe(inputs: Path, delivery: Path):
    return _call("inspect", inputs=_path(inputs), delivery=_path(delivery))


def _regular_files(folder):
    entries = list(folder.iterdir())
    if any(p.is_symlink() or not p.is_file() for p in entries):
        raise ValueError("non-regular workspace entry")
    return entries


def _basename(n):
    return (isinstance(n, str) and re.fullmatch(r'[^<>:/\\|?*"\x00-\x1f]{1,180}', n)
            and n == n.rstrip(" .") and not PureWindowsPath(n).is_reserved())


def _worker(op, **opts):
    image, lib, sdk, gate = _methods()
    docker = lib["docker"]
    if op == "inspect":
        result = docker("run", "--rm", *LIMITS, *_ro(Path(opts["inputs"]), "/inputs"),
                        *_ro(Path(opts["delivery"]), "/delivery"), image, "timeout", "30",
                        "python3", "-I", "-c", INSPECT)
        result.check_returncode()
        return json.loads(result.stdout)
    if op != "edit":
        raise ValueError("unknown operation")
    k = opts["k"]
    root, current, candidate = (Path(opts[n]).resolve(strict=True)
                                for n in ("root", "current", "candidate"))
    manifest = json.loads((root / "manifest.json").read_bytes())
    if not re.fullmatch(r"officeval_\d{3}", k) or k not in manifest["tasks"] or manifest["image"] != image:
        raise ValueError("unknown task or image")
    original = DATA / k
    if any(candidate == p or candidate.is_relative_to(p) for p in (DATA, PA, current)):
        raise ValueError("candidate must be a separate working directory")
    if any(candidate.iterdir()):
        raise ValueError("candidate not empty")
    inputs = manifest["inputs"][k]
    if {p.name: _hash(p) for p in _regular_files(original)} != inputs:
        raise ValueError("frozen input mismatch")
    all_units = manifest["contracts"][k]["units"]
    approved = {u["name"]: u for u in all_units}
    if (not all(_basename(n) for n in approved) or len({n.casefold() for n in approved}) != len(all_units)
            or any(u.get("base") is not None and u["base"] not in inputs for u in all_units)):
        raise ValueError("invalid ownership manifest")
    names = [u["name"] if isinstance(u, dict) else u for u in opts["units"]]
    if not names or len(set(names)) != len(names) or not set(names) <= approved.keys():
        raise ValueError("invalid owned subset")
    seeds = {}
    for f in _regular_files(current):
        if f.name not in approved:
            raise ValueError("unknown existing output")
        seeds[f.name] = _hash(f)
        shutil.copyfile(f, candidate / f.name)
    seeded = [(f"/draft/seed{i}", n) for i, n in enumerate(names) if n in seeds]
    nm = "ov-hg-" + uuid.uuid4().hex
    try:
        docker("run", "-d", "--name", nm, *LIMITS, *_ro(original, "/input"), *_ro(sdk, "/opt/sdk.py"),
               *sum((_ro(current / n, dest) for dest, n in seeded), []),
               "--tmpfs", "/out:rw,nosuid,nodev,noexec,size=128m,mode=1777",
               image, "sleep", "300").check_returncode()
        docker("exec", nm, "python3", "-I", "-c", "import json,shutil,sys; "
               "[shutil.copyfile(p,'/out/'+n) for p,n in json.loads(sys.argv[1])]",
               json.dumps(seeded)).check_returncode()
        proc = docker("exec", "-i", nm, "bash", "-c",
                      'timeout -k 2 75 python3 -I /opt/sdk.py "$1" 2>&1 | '
                      '{ head -c 6000; cat >/dev/null; }; exit ${PIPESTATUS[0]}',
                      "--", json.dumps([approved[n] for n in names]), data=opts["code"].encode())
        saved = []
        if proc.returncode == 0:
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp)
                stage.chmod(0o755)
                offered = lib["collect"](nm, stage)
                # Unowned outputs must neither be verified nor become candidate bytes.
                for n in offered.keys() - set(names):
                    (stage / n).unlink()
                checked = docker("run", "--rm", *LIMITS, *_ro(stage, "/out"), *_ro(gate, "/opt/gate.py"),
                                 image, "timeout", "30", "python3", "-I", "/opt/gate.py")
                checked.check_returncode()
                readable = set(json.loads(checked.stdout))
                for n in names:
                    if n in readable and n in offered and offered[n] not in {*inputs.values(), seeds.get(n)}:
                        shutil.copyfile(stage / n, candidate / n)
                        saved.append(n)
        return dict(saved=saved, rc=proc.returncode, output=proc.stdout.decode(errors="replace")[:6000])
    finally:
        docker("rm", "-f", nm)


# The inspector never extracts a ZIP or follows relationships. All parsing is inside Docker.
INSPECT = r"""
import itertools,json,re,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
budget=12*1024*1024
def readxml(z,n):
    global budget
    i=z.getinfo(n)
    if i.file_size>min(budget,2*1024*1024): return None
    budget-=i.file_size
    b=z.read(i)
    if b'<!' in b or b'\0' in b: return None
    return ET.fromstring(b)
def texts(r):
    if r is None: return []
    return [x.text[:90] for x in itertools.islice((x for x in r.iter()
            if x.tag.endswith('}t') and x.text and x.text.strip()),8)]
def fact(p):
    d={'name':p.name[:180],'bytes':p.stat().st_size}
    if d['bytes']>32*1024*1024 or p.suffix.lower() not in {'.docx','.xlsx','.xlsm','.pptx'}: return d
    try:
        with zipfile.ZipFile(p) as z:
            names=z.namelist()
            if len(names)>4000: return d
            if 'word/document.xml' in names: d['body_samples']=texts(readxml(z,'word/document.xml'))
            if 'xl/workbook.xml' in names:
                r=readxml(z,'xl/workbook.xml')
                if r is not None: d['sheets']=[x.get('name','')[:80] for x in r.findall('.//{*}sheet')[:12]]
                dims={}
                for n in sorted(n for n in names if re.fullmatch(r'xl/worksheets/sheet\d+.xml',n))[:5]:
                    s=readxml(z,n)
                    dim=None if s is None else s.find('{*}dimension')
                    if dim is not None: dims[n.rsplit('/',1)[-1]]=dim.get('ref','')[:32]
                d['sheet_part_dimensions']=dims
            slides=sorted((n for n in names if re.fullmatch(r'ppt/slides/slide\d+.xml',n)),key=lambda n:int(re.search(r'\d+',n).group()))
            if slides:
                d.update(slide_count=len(slides),slide_first_text=[texts(readxml(z,n))[:1] for n in slides[:8]])
    except Exception as e: d['unreadable']=type(e).__name__
    return d
result={}
for label in ('inputs','delivery'):
    ps=sorted(p for p in Path('/'+label).iterdir() if not p.is_symlink() and p.is_file())
    result[label]={'count':len(ps),'files':[fact(p) for p in ps[:10]]}
print(json.dumps(result,ensure_ascii=False))
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("folders", nargs="*", type=Path)
    args = parser.parse_args()
    if not args.worker and len(args.folders) != 2:
        parser.error("supply INPUTS and DELIVERY folders")
    print(json.dumps(_worker(**json.load(sys.stdin)) if args.worker else describe(*args.folders)))
