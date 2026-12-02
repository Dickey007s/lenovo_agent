"""Post-run diagnostic: detect date/field misbindings without consulting gold values."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from .demo2_transition_pairs import save


def trace(plan, answer, roles):
    witnesses=plan["witnesses"]
    if len(witnesses)!=1:
        return {"status":"not_applicable"}
    cells=answer.get("items") if isinstance(answer,dict) else None
    if not isinstance(cells,dict) or len(roles)!=2 or len(set(roles))!=2:
        return {"status":"bad_structure"}
    gaps=[]
    for k,side,other in zip(roles,("older","newer"),("newer","older"),strict=True):
        cell=cells.get(k)
        refs=cell.get("refs") if isinstance(cell,dict) else None
        if not isinstance(refs,list) or not all(isinstance(x,str) for x in refs):
            return {"status":"bad_structure"}
        if not set(witnesses[0][side]).intersection(refs) or set(witnesses[0][other]).intersection(refs):
            gaps.append(k)
    return {"status":"check_fields","fields":gaps} if gaps else {"status":"anchors_match_only"}


def diagnose(directory):
    read=lambda f:json.loads((directory/f).read_bytes())
    f=read("freeze.json")
    rows={}
    for t in f["spec"]["tasks"]:
        plan=f["decisions"][t["id"]]
        if not plan["witnesses"]: continue
        # Both task forms explicitly ask for the older disposition then the newer one.
        keys=list(t["fields"])
        original=read(t["id"]+".json")["answers"]["CC"]
        v={"original":original,"swap_dates":deepcopy(original),"omit_new_source":deepcopy(original),
           "false_value_right_source":deepcopy(original)}
        a,b=[v["swap_dates"]["items"][k] for k in keys]
        a["refs"],b["refs"]=b["refs"],a["refs"]
        v["omit_new_source"]["items"][keys[1]]["refs"]=[]
        k,wrong=t["critical"][0]
        v["false_value_right_source"]["items"][k]["value"]=wrong
        rows[t["id"]]={op:trace(plan,ans,keys) for op,ans in v.items()}
    return dict(scope="post-hoc fault injection; not a live run or a semantic verifier", rows=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    result=diagnose(a.directory)
    save(a.output,result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
