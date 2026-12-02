"""Rebuild paired effects and exhibit a changed input when a judgment is unstable."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path

from . import demo2_residual_rule_review as study


def witnesses(c):
    data=c["packet"]["证据卡"]["F1"]
    if c["family"]=="pm":
        flags=data["不同环境的异常标记"]
        options=[(False,True) if f is None else (f,) for _,f in flags]
        worlds=((dict((name,v) for (name,f),v in zip(flags,vs,strict=True) if f is None),study.label_pm(vs))
                for vs in product(*options))
    elif c["family"]=="sales":
        vals=data["预先核实的数值"]
        keys=data["事实"]
        options=[(0,8) if v is None else (v,) for v in vals]
        worlds=((dict((k,v) for k,f,v in zip(keys,vals,vs,strict=True) if f is None),study.label_sales(*vs))
                for vs in product(*options))
    else:
        worlds=(({"中频是否含3%":inclusive},study.label_ux(data["研究构造计数"],data["总计"],inclusive))
                for inclusive in (False,True))
    proof={}
    for slots,label in worlds:
        proof.setdefault(label,slots)
    assert sorted(proof)==c["possible"]
    return proof


def audit(run):
    cases=study.load(run/"freeze.json")["cases"]
    totals={}
    paired={}
    costs=Counter()
    proofs={}
    for c in cases:
        case_id=c["id"]
        path=run/case_id
        frozen=study.load(path/"scores.json")
        scores={}
        for arm in ("draft","self","blind"):
            p=path/(arm+".json")
            rec=study.load(p) if p.exists() else {}
            if rec:
                costs["calls"]+=1
                costs["tokens"]+=rec["receipt"].get("tokens") or 0
            try:
                value=json.loads(rec["raw"]) if rec.get("raw") else None
            except ValueError:
                value=None
            scores[arm]=study.grade(value,c)
            assert frozen[arm]==scores[arm]
            totals.setdefault(arm,Counter()).update({k:int(v) for k,v in scores[arm].items()})
        for k in ("deliverable","status","false_answer"):
            change=paired.setdefault(k,{"self_only":[],"blind_only":[]})
            if scores["self"][k]!=scores["blind"][k]:
                change["self_only" if scores["self"][k] else "blind_only"].append(case_id)
        proofs[case_id]=witnesses(c)
    return dict(totals=totals,paired=paired,costs=costs,proofs=proofs)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--summary",type=Path)
    args=p.parse_args()
    summary=audit(args.path)
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    if args.summary:
        study.api.save(args.summary,summary)
