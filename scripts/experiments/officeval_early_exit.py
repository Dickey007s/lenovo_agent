"""Replay 'stop at first structurally readable file' without using scores or new calls."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

def main(root):
    source=Path("outputs/officeval-core20-20261124/self_contract")
    out=root/"early_exit"
    out.mkdir(parents=True,exist_ok=False)
    def put(p,x):
        with p.open("x",encoding="utf8") as f: json.dump(x,f,indent=2,ensure_ascii=False)
    man=json.loads((source/"manifest.json").read_bytes())
    put(out/"manifest.json",{**man,"arm":"early_exit","policy":"replay self_contract until first positive readable_count else original end","new_calls":0})
    for k in man["tasks"]:
        src=source/k
        dest=out/k
        (dest/"delivery").mkdir(parents=True)
        result=json.loads((src/"result.json").read_bytes())
        counts=result.get("readable_counts",[])
        assert len(counts) in (0,3)
        step=next((i for i,v in enumerate(counts,1) if v>0),len(counts))
        select=src/f"candidate-{step}" if step and counts[step-1] else src/"delivery"
        files={}
        for p in select.iterdir():
            shutil.copyfile(p,dest/"delivery"/p.name)
            files[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
        put(dest/"result.json",dict(status="submitted" if files else "no_submission",files=files,
            decision="first_readable" if step else "inherited",logical_prefix_calls=step,baseline_rescue_calls=len(counts)))

if __name__=="__main__":
    main(Path(sys.argv[1]))
