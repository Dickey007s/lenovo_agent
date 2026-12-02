"""Offline PA-20 ablation: publish first complete package, never consult scores."""
import argparse
import json
import shutil
from pathlib import Path

from officeval_wo02_record import sha256


def read(path):
    return json.loads(path.read_bytes())


def put(path,data):
    with path.open("x",encoding="utf8") as f:json.dump(data,f,ensure_ascii=False,indent=2)


def main(src,root):
    root.mkdir(parents=True,exist_ok=False)
    m=read(src/"manifest.json")
    put(root/"manifest.json",{**m,"publication_policy":"first complete else observed final","parent":src.as_posix(),
                               "selector_sha256":sha256(Path(__file__))})
    for a in ("PA","PAD"):
        suite=root/a
        suite.mkdir()
        put(suite/"manifest.json",{**read(root/"manifest.json"),"arm":a})
        for k in m["tasks"]:
            dst=suite/k/"delivery"
            dst.mkdir(parents=True)
            end=read(src/a/k/"result.json")
            if end["status"]=="infrastructure_error":raise ValueError("incomplete source run")
            groups=m["contracts"][k]["units"]
            groups=[[u] for u in groups] if m["contracts"][k]["kind"]=="independent" else [groups]
            steps=end["steps"];events=end["events"]
            assert len(steps)==len(events)==2*len(groups)
            files={};selection=[]
            for j,g in enumerate(groups):
                e1,e2=events[2*j:2*j+2]
                want={u["name"] for u in g}
                assert want==set(e1["owned"])==set(e2["owned"])
                # Reuse parent if neither first nor second earned full coverage.
                if set(e1["accepted"])==want:
                    selected=e1["accepted"];path=(src/steps[2*j]).parent/"candidate-1";choice=1
                else:
                    selected={n:h for n,h in end["files"].items() if n in want}
                    path=src/a/k/"delivery";choice="parent"
                selection.append(choice)
                for n,h in selected.items():
                    assert sha256(path/n)==h
                    shutil.copyfile(path/n,dst/n);files[n]=h
            complete=set(files)=={u["name"] for u in m["contracts"][k]["units"]}
            put(dst.parent/"result.json",dict(status="submitted" if files else "no_submission",files=files,
                complete=complete,steps=steps,selection=selection))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("src","root"):p.add_argument(arg,type=Path)
    a=p.parse_args();main(a.src,a.root)
