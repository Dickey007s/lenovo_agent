"""Frozen mechanism ablations: no official scores in routing, handoff, or selection."""
import argparse
import concurrent.futures
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import shutil

from officeval_core20 import OLD, DATA, IDS
import officeval_contract_agent as rescue

BASE=Path("outputs/officeval-core20-20261124")
RWC=("A_raw","B_view","C_isolated","D_mask")
RWC2=("H_reminder","S_self","I_independent")
ARMS=("cold_three","history_scout","history_mask",*RWC,*RWC2)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("arm",choices=ARMS)
    p.add_argument("root",type=Path)
    p.add_argument("--forced",action="store_true",help="RWC02F: one frozen task per original intent")
    args=p.parse_args()
    manifest_path=BASE/"self_contract/manifest.json"
    man=json.loads(manifest_path.read_bytes())
    tasks=man["tasks"]
    assert tasks==[f"officeval_{n:03}" for n in IDS]
    if args.forced:
        from officeval_writer_questions import forced_tasks
        assert args.arm in RWC2
        tasks=forced_tasks(man)
        assert len(tasks)==7
    source=OLD/"frozen-solver.py"
    assert hashlib.sha256(source.read_bytes()).hexdigest()==man["baseline_sha256"]
    cfg=dict(line.split("=",1) for line in Path(".env").read_text(encoding="utf-8-sig").splitlines()
             if line.startswith(("LLM_BASE_URL=","LLM_MODEL=","LLM_API_KEY=")))
    cfg={k:v.strip().strip("\"'") for k,v in cfg.items()}
    assert cfg["LLM_MODEL"]==man["model"]
    impl=runpy.run_path(str(source))
    impl["docker"]("image","inspect",man["image"]).check_returncode()
    out=args.root/args.arm
    out.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(rescue.__file__,out/"frozen-rescue.py")
    shutil.copyfile(__file__,out/"frozen-launcher.py")
    meta={**man,"arm":args.arm,"method_sha256":hashlib.sha256(Path(rescue.__file__).read_bytes()).hexdigest(),
        "trigger":"initial no_submission; 5 submitted copied","history":args.arm!="cold_three",
        "logical_calls_per_trigger":3,"new_calls_per_trigger":3 if args.arm=="cold_three" else 2,
        "parent_comparator_sha256":hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "scout":"absent" if args.arm=="cold_three" else "frozen contract/step-1, independent, masked in history_mask",
        "scope":"development panel. API timing and random draws not matched."}
    if args.arm in (*RWC,*RWC2):
        version=("02F" if args.forced else "02") if args.arm in RWC2 else "01"
        protocol=Path(f"docs/evidence/DEMO2-OFFICEVAL-RWC{version}-PROTOCOL-20261124.md")
        module=Path(rescue.__file__).with_name("officeval_source_view.py")
        shutil.copyfile(protocol,out/"protocol.md")
        shutil.copyfile(module,out/module.name)
        meta.update(protocol_sha256=hashlib.sha256(protocol.read_bytes()).hexdigest(),
                    view_sha256=hashlib.sha256(module.read_bytes()).hexdigest(),history=True,
                    read_history=args.arm in RWC[:2],logical_calls_per_trigger=3,new_calls_per_trigger=2 if args.arm=="D_mask" else 3,
                    scout="one read slot in isolated filesystem; C read has no prior trajectory, D reuses C stdout masked")
        if args.arm in RWC2:
            fr=args.root/"questions"/"frozen.json"
            assert (fr.parent/"protocol.md").read_bytes()==protocol.read_bytes()
            meta.update(cap=14 if args.arm=="H_reminder" else 15,
                        read_history=args.arm=="S_self",question_set_sha256=hashlib.sha256(fr.read_bytes()).hexdigest(),
                        logical_calls_per_trigger="1 shared question + 2 writer + 1 read only for ask in S/I",
                        new_calls_per_trigger="H: 2; S/I: ask=3, ready=0",
                        incremental_calls_on_no_submission="varies by frozen question and treatment",
                        scout="H no dedicated reader; S has author history; I isolated except shared question and literal reminder")
            if args.forced:
                meta.update(tasks=tasks,metadata=[v for v in man["metadata"] if v["id"] in tasks],
                            trigger="one originally unsubmitted task per intent; forced source question",
                            scope="post-trigger diagnostic; nonrandom development subset, not a natural routing score")
    impl["dump"](out/"manifest.json",meta)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        counts=Counter(pool.map(lambda k:rescue.solve(impl,DATA,out,k,cfg,man["image"],args.arm,paired_root=BASE),tasks))
    impl["dump"](out/"execution-counts.json",dict(counts))

if __name__=="__main__":
    main()
