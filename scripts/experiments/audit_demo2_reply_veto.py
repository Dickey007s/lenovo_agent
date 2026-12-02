"""Score frozen decision paths including the zero-call source and always-empty policies."""
from collections import Counter
import json
from pathlib import Path
import sys
from .demo2_field_deferral import grade,series,view
from .demo2_reply_prior import DEV,reply
from .demo2_reply_veto import MODES,fit,nominate,pick


def audit(d):
    ref={r["id"]:r for r in json.loads(DEV.read_bytes())["data"]}
    cal=[r for r in d["rows"] if r["phase"]=="cal"]
    test=[r for r in d["rows"] if r["phase"]=="test"]
    p,_=fit(cal,MODES)
    assert list(p)==d["policy"] and list(fit(cal,("prior","blank","self"))[0])==d["without_independent"]
    assert len({series(r["meeting"]) for r in d["rows"]})==len(d["rows"])
    totals={}
    changes=[]
    ceiling=Counter()
    for r in d["rows"]:
        assert (r["key"],r["group"])==nominate(r["proposed"],r["first"])
        if r in test: assert r["action"]==pick(r,p)
        methods={"learned":pick(r,p),"no_blind":pick(r,d["without_independent"]),
                 "base":"base","self":pick(r,("self","any")),"blind":pick(r,("blind","any")),
                 "source":"source","empty":"empty"}
        ids=d["freeze"]["cases"][r["phase"]][r["meeting"]]
        gold={}
        for k,i in zip(("A","B"),ids,strict=True):
            src=ref[i]
            assert src["title"]==r["meeting"]
            turns=view(src)["turns"]
            candidate=reply(src)[0]
            assert candidate==r["proposed"][k]
            gold[k]={}
            for m in ("base",*MODES,"source","empty"):
                spans=candidate if m=="source" else [] if m=="empty" else r["spans"][k][m]
                if m in MODES and k!=r["key"]: assert spans==r["spans"][k]["base"]
                assert spans is None or spans==[] or spans==candidate
                g=grade(spans,turns,src["answers"]["text"])
                if m not in ("source","empty"): assert g==r["fields"][k][m]
                gold[k][m]=g
        if r not in test: continue
        exact_limits=[max(gold[k][m]["exact"] for m in ("source","empty")) for k in ("A","B")]
        ceiling["exact"]+=sum(exact_limits)
        ceiling["packet"]+=int(all(exact_limits))
        ceiling["f1"]+=sum(max(gold[k][m]["f1"] for m in ("source","empty")) for k in ("A","B"))
        for name,m in methods.items():
            scores=[gold[k][m] for k in ("A","B")]
            t=totals.setdefault(name,Counter())
            for g in scores: t.update(g)
            t["packet"]+=int(all(g["exact"] for g in scores))
            keys=[] if m in ("source","empty") else ["base"]+([m] if m in ("self","blind") else [])
            t["calls"]+=len(keys)
            t["tokens"]+=sum(r["calls"][key].get("tokens") or 0 for key in keys)
        changes.append(dict(doc=r["meeting"],key=r["key"],group=r["group"],route=r["action"],
                            delta_blind=round(sum(gold[k][methods["blind"]]["f1"]-gold[k]["base"]["f1"] for k in gold)/2,3)))
    for v in totals.values(): v["f1"]/=(2*len(test))
    ceiling["f1"]/=(2*len(test))
    calls=[c for r in d["rows"] for c in r["calls"].values()]
    return dict(n=len(test),policy=p,options=d["options"],totals=totals,changes=changes,ceiling=ceiling,physical_calls=len(calls),
                physical_tokens=sum(c.get("tokens") or 0 for c in calls),unmetered=sum(c.get("tokens") is None for c in calls))


if __name__=="__main__": print(json.dumps(audit(json.loads(Path(sys.argv[1]).read_bytes())),indent=2))
