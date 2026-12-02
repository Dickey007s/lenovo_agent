"""Recompute every field against frozen source and count shared draft calls only once."""
import argparse
import json
from pathlib import Path

from .demo2_public_preset_routes import ARMS, fixed, score


def audit(root):
    def load(name): return json.loads((root/name).read_bytes())
    f=load("freeze.json")
    ref=fixed(f["left"],f["right"])
    if ref!=f["reference"]: raise ValueError("source-derived answer changed")
    indexed={}
    for rep in range(1,len(f["orders"])+1):
        for arm in ("direct",*ARMS):
            r=load(f"{rep}-{arm}.json")
            if (rep,arm)!=(r["rep"],r["arm"]) or r["score"]!=score(r["output"],ref):
                raise ValueError("receipt does not reproduce")
            indexed[rep,arm]=r
        if indexed[rep,"direct"]["calls"]!=indexed[rep,"full_history"]["calls"][:1]:
            raise ValueError("draft was not the nested first call")
    totals={}
    for arm in ("direct",*ARMS):
        subset=[r for (_,k),r in indexed.items() if k==arm]
        calls=[c for r in subset for c in r["calls"]]
        totals[arm]=dict(n=len(subset),passed=sum(r["score"]["usable"] for r in subset),
            calls=len(calls),tokens=sum(c.get("tokens") or 0 for c in calls),
            missing_usage=sum(c.get("tokens") is None for c in calls))
    contrasts={}
    for arm in ("direct","full_history","serial"):
        pairs=[(r["score"]["usable"],indexed[i,arm]["score"]["usable"]) for (i,k),r in indexed.items() if k=="isolated"]
        contrasts[arm]=dict(rescued=pairs.count((True,False)),spoiled=pairs.count((False,True)),
            both_pass=pairs.count((True,True)),both_fail=pairs.count((False,False)))
    return dict(freeze=f,totals=totals,isolated_vs=contrasts,unique_calls=sum(totals[a]["calls"] for a in ARMS),
                rows=list(indexed.values()))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    report=audit(a.root)
    with a.output.open("x",encoding="utf8") as stream: json.dump(report,stream,ensure_ascii=False,indent=2)
    print(report["totals"],report["isolated_vs"],report["unique_calls"])
