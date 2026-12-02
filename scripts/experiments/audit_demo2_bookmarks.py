"""Replay shortlist scoring, route selection and per-strategy billing without a provider."""
import itertools
import json
from pathlib import Path
import sys

from .demo2_disputed_bookmarks import measure, parse


def audit_confirmation(data):
    rows=data["rows"]
    plan=data["freeze"]["meetings"]
    assert len(rows)==len(plan)==len({r["doc"] for r in rows})
    totals={}
    for r,m in zip(rows,plan,strict=True):
        assert all(r[k]==v for k,v in m.items())
        a,b=r["answers"]["single"],r["answers"]["standalone"]
        assert r["active"]==bool(a and len(a)==2)
        expected=(sorted(set(a)&set(b)) or r["answers"]["independent_free"]) if a and b and r["active"] else (None if r["active"] else a)
        assert r["answers"]["independent"]==expected
        for s,ids in r["answers"].items():
            assert ids is None or parse({"ids":ids},m["ids"])==ids
            z=measure(ids,r["ranges"])
            assert z==r["score"][s]
            t=totals.setdefault(s,dict(passed=0,miss=0,stray=0,invalid=0,calls=0,tokens=0,rescue=0,spoil=0))
            for k in ("miss","stray","invalid"): t[k]+=z[k]
            t["passed"]+=z["pass"]
            t["rescue"]+=bool(z["pass"] and not r["score"]["standalone"]["pass"])
            t["spoil"]+=bool(not z["pass"] and r["score"]["standalone"]["pass"])
            t["calls"]+=len(r["paths"][s])
            t["tokens"]+=sum(r["calls"][k]["tokens"] for k in r["paths"][s])
    return dict(policy=totals,total_calls=sum(len(r["calls"]) for r in rows))


def audit(data):
    rows=data["rows"]
    planned=data["freeze"]["cases"]
    assert len(rows)==len(planned)==len({m["doc"] for m in planned})
    strategies=("single","self_raw","self","blind_raw","blind","router")
    totals={s:dict(passed=0,miss=0,stray=0,invalid=0,calls=0,tokens=0,rescue=0,spoil=0) for s in strategies}
    opportunities=[]
    for m,r in zip(planned,rows,strict=True):
        assert all(r[k]==v for k,v in m.items())
        assert r["delegate"]==(abs(r["top"][0]-r["top"][1])>2)
        a=r["answers"]
        assert set(a)==set(strategies)
        assert a["router"]==a["blind" if m["delegate"] else "single"]
        assert r["paths"]["router"]==r["paths"]["blind" if m["delegate"] else "single"]
        ceiling=any(measure(x,r["ranges"])["pass"] for k in (1,2) for x in itertools.combinations(r["ids"],k))
        assert r["ceiling"]==ceiling
        for s in strategies:
            assert a[s] is None or parse({"ids":a[s]},r["ids"])==a[s]
            z=measure(a[s],r["ranges"])
            assert z==r["score"][s]
            t=totals[s]
            for key in ("miss","stray","invalid"): t[key]+=z[key]
            t["passed"]+=z["pass"]
            t["rescue"]+=bool(z["pass"] and not r["score"]["single"]["pass"])
            t["spoil"]+=bool(not z["pass"] and r["score"]["single"]["pass"])
            calls=[r["calls"][i] for i in r["paths"][s]]
            t["calls"]+=len(calls)
            t["tokens"]+=sum(c["tokens"] for c in calls if c.get("tokens") is not None)
        opportunities.append([m["doc"],m["delegate"],ceiling,*[r["score"][s]["pass"] for s in ("single","self","blind")]])
    return dict(policy=totals,cases=opportunities,total_calls=sum(len(r["calls"]) for r in rows),
                unmetered=sum(c.get("tokens") is None for r in rows for c in r["calls"].values()))


if __name__=="__main__":
    data=json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps((audit if "cases" in data["freeze"] else audit_confirmation)(data),indent=2))
