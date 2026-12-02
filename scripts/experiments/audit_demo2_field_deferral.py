"""Verify spans against pinned source and compare deployment policies, not exploration costs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from .demo2_field_deferral import ARMS, CACHE, action, grade, learn, outcome, series, state, view


def audit(data,raw):
    assert hashlib.sha256(raw).hexdigest()==data["freeze"]["sha256"]
    ref={r["id"]:r for r in json.loads(raw)["data"]}
    rows=data["rows"]
    assert len(rows)==20 and len({series(r["meeting"]) for r in rows})==20
    cal=[r for r in rows if r["phase"]=="cal"]
    test=[r for r in rows if r["phase"]=="test"]
    assert len(cal)==len(test)==10
    answerable=Counter()
    for r in rows:
        t=r["meeting"]
        ids=data["freeze"]["case_ids"][r["phase"]][t]
        for k,qid in zip(("A","B"),ids,strict=True):
            src=ref[qid]
            assert src["title"]==t
            turns=view(src)["turns"]
            answerable[(r["phase"],bool(src["answers"]["text"]))]+=1
            for a in ARMS:
                ss=r["spans"][k][a]
                if ss is not None: assert all(0<=l<h<=len(turns[i]) for i,l,h in ss)
                assert grade(ss,turns,src["answers"]["text"])==r["grade"][k][a]
            assert state(r["spans"][k]["base"])==r["state"][k]
    pols={}
    for name,arms in [("any",("self","blind")),("self_only",("self",)),("blind_only",("blind",))]:
        p,_=learn(cal,arms)
        assert list(p)==data["locked"][name]
        pols[name]=p
    policies={"base":("base","all"),**pols,"self_A":("self","all"),"blind_A":("blind","all")}
    totals={}
    examples=[]
    for name,p in policies.items():
        sums=Counter()
        for r in test:
            act=action(r["state"],p)
            if name=="any":
                assert r["policy_action"]==(list(act) if act else None)
            z,base=outcome(r,act),outcome(r,None)
            traces=["base"]+([act[0]+"_"+act[1]] if act else [])
            sums.update(z)
            sums["calls"]+=len(traces)
            sums["tokens"]+=sum(r["calls"][key].get("tokens") or 0 for key in traces)
            sums["unmetered"]+=sum(r["calls"][key].get("tokens") is None for key in traces)
            sums["rescued"]+=z["handoff"]>base["handoff"]
            sums["spoiled"]+=z["handoff"]<base["handoff"]
            if name=="any":
                examples.append([r["meeting"],act,round(z["f1"]-base["f1"],3)])
        sums["f1"]/=len(test)
        totals[name]=dict(sums)
    calls=[c for r in rows for c in r["calls"].values()]
    return dict(selected=pols,totals=totals,examples=examples,counts={str(k):v for k,v in answerable.items()},
                physical_calls=len(calls),physical_tokens=sum(c.get("tokens") or 0 for c in calls),
                physical_unmetered=sum(c.get("tokens") is None for c in calls))


if __name__=="__main__":
    print(json.dumps(audit(json.loads(Path(sys.argv[1]).read_bytes()),CACHE.read_bytes()),indent=2))
