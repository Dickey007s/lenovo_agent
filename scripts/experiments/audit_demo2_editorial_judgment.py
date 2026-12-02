"""Recompute structured markers and distinguish citation repair from a changed recommendation."""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import demo2_editorial_judgment as study


def load(p):
    return json.loads(p.read_bytes())


def audit(path):
    f=load(path/"freeze.json")
    numeric=f.get("numeric",False)
    scores=Counter()
    calls=0
    tokens=0
    comparisons={}
    for case,spec in f["spec"].items():
        keys=f["packets"][case]["passages"]
        keys={int(k) for k in keys} if numeric else set(keys)
        strengths={}
        for arm,expected in load(path/case/"scores.json").items():
            r=path/case/(arm+".json")
            rec=load(r) if r.exists() else {}
            if rec:
                calls+=1
                tokens+=rec["receipt"].get("tokens") or 0
            obj=rec.get("result")
            flags=study.grade(obj,spec,keys,numeric)
            assert flags==expected
            for k,v in flags.items():
                scores[(arm,k)]+=int(v)
            complete=all(flags[k] for k in ("scope","both_sides","boundary"))
            scores[(arm,"complete")]+=int(complete)
            pooled=False
            if flags["valid"]:
                fields=("scope_refs","tradeoff_refs","boundary_refs")
                union=list({v for k in fields for v in obj[k]})
                diagnostic=study.grade(obj|dict.fromkeys(fields,union),spec,keys,numeric)
                pooled=all(diagnostic[k] for k in ("scope","both_sides","boundary"))
            scores[(arm,"pooled_role_diagnostic")]+=int(pooled)
            strengths[arm]={"candidate":obj.get("action") if isinstance(obj,dict) else None,
                            "complete":complete,"pooled_role_diagnostic":pooled,"flags":flags}
        self_row,blind_row=strengths["self"],strengths["blind"]
        comparisons[case]=dict(candidate_changed=self_row["candidate"]!=blind_row["candidate"],
            blind_gain=blind_row["complete"] and not self_row["complete"],
            blind_loss=self_row["complete"] and not blind_row["complete"],arms=strengths)
    return dict(calls=calls,tokens=tokens,results={
        a:{k:v for (arm,k),v in scores.items() if a==arm} for a in ("draft","self","blind","challenge")},
        comparisons=comparisons)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("run",type=Path)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    out=audit(a.run)
    print(json.dumps(out,indent=2))
    if a.out:
        study.save(a.out,out)
