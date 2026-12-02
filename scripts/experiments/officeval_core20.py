"""Run a frozen, broad-coverage development panel, not a random held-out set."""
import argparse
import concurrent.futures
import hashlib
import json
import runpy
from collections import Counter
from pathlib import Path

IDS = (3,5,15,24,27,33,36,38,41,42,48,55,62,74,75,86,88,90,95,100)
OLD = Path("outputs/officeval-full-20261123/whole-single-v3")
DATA = Path("outputs/ov-full-data")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("arm",choices=("single","contract","self_contract"))
    p.add_argument("output",type=Path)
    args=p.parse_args()
    source=OLD/"frozen-solver.py"
    original=json.loads((OLD/"manifest.json").read_text())
    assert hashlib.sha256(source.read_bytes()).hexdigest()==original["harness_sha256"]
    impl=runpy.run_path(str(source))
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    image=original["image"]
    assert cfg["LLM_MODEL"]==original["model"]
    impl["docker"]("image","inspect",image).check_returncode()
    tasks=[f"officeval_{i:03}" for i in IDS]
    rows=[json.loads((DATA/"tasks"/(k+".json")).read_text()) for k in tasks]
    assert all(len({r[f] for r in rows})==7 for f in ("operation_intent","domain"))
    args.output.mkdir(parents=True,exist_ok=False)
    manifest=dict(tasks=tasks,arm=args.arm,model=cfg["LLM_MODEL"],cap=11,image=image,
        baseline_sha256=original["harness_sha256"],dataset_revision="cd6ba6d8fb83b3fb551e24eebc20e1fb0bd154a5",
        selected_by="coverage of intent, domain, file work and known mechanism cases; no random holdout",
        metadata=[{f:r[f] for f in ("id","domain","operation_intent","human_labor_time","task_price_proxy","price_source")} for r in rows])
    if args.arm!="single":
        import officeval_contract_agent as alt
        manifest.update(cap=14, incremental_calls_on_no_submission=3,
                        prefix="frozen paired single trajectory; no grades accessible to solver",
                        parent_manifest_sha256=hashlib.sha256((args.output.parent/"single"/"manifest.json").read_bytes()).hexdigest())
        manifest["method_sha256"]=hashlib.sha256(Path(alt.__file__).read_bytes()).hexdigest()
    impl["dump"](args.output/"manifest.json",manifest)
    def one(k):
        if args.arm=="single":
            return impl["solve"](DATA,args.output,k,cfg,image)
        return alt.solve(impl,DATA,args.output,k,cfg,image,args.arm)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        counts=Counter(pool.map(one,tasks))
    impl["dump"](args.output/"execution-counts.json",dict(counts))


if __name__=="__main__":
    main()
