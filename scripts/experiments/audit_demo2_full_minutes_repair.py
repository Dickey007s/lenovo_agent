"""Rebuild source hashes, routing, evidence changes and per-policy costs without an API."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from .demo2_full_minutes_repair import ARMS,CACHE,DEV,estimate,extend,focus,gold,group,parse,pick,public,score,series


def delta(before,after,target):
    if before is None or after is None:
        return {"uncomparable":1}
    a,b,g=map(set,(before,after,target))
    return dict(added_right=len((b-a)&g),added_wrong=len((b-a)-g),
                dropped_right=len((a-b)&g),dropped_wrong=len((a-b)-g))


def audit(d):
    plan=d["freeze"]["cases"]
    assert len(plan)==len({series(m["meeting"]) for m in plan})==len(d["rows"])
    docs={r["id"]:r for p in (DEV,CACHE/"train.json") for r in json.loads(p.read_bytes())["data"]}
    cal=[r for r in d["rows"] if r["meta"]["phase"]=="cal"]
    p,_=estimate(cal,("extend","self","blind"))
    simple,_=estimate(cal,("extend","self"))
    assert list(p)==d["locked"]["policy"] and list(simple)==d["locked"]["no_blind"]
    tables={}
    calls=[]
    cases=[]
    mismatches=[]
    losses={}
    for m,r in zip(plan,d["rows"],strict=True):
        assert m==r["meta"]
        raw=(CACHE/(m["meeting"]+".json")).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==m["raw_sha"]
        rows=public(json.loads(raw)["sentences"])
        txt="\n".join(f"{i} S{s}: {t}" for i,s,t in rows)
        assert hashlib.sha256(txt.encode()).hexdigest()==m["public_sha"] and len(rows)==m["nsent"]
        g=gold(m)
        assert g==r["gold"]
        for k,j in zip("AB",m["qids"],strict=True):
            if bool(g[k])==docs[j]["is_impossible"]: mismatches.append([m["meeting"],k])
        a=r["answers"]
        base=a["base"]
        valid=parse({"answers":base},"AB",len(rows)) is not None
        key=(m["previous_focus"] or focus(base,rows)) if valid else None
        assert key==r["key"] and (not key or extend(base[key],rows)==a["extend"][key])
        for arm in ARMS:
            assert score(a[arm],g)==r["scores"][arm]
            assert all(a[arm][k]==base[k] for k in "AB" if k!=key)
            for k,v in a[arm].items():
                assert v is None or parse({"answers":{k:v}},k,len(rows)) is not None
        if m["phase"]!="cal": assert r["choice"]==pick(r,p)
        right={k:base[k]==g[k] for k in "AB"}
        cap_any=int(any(right.values()))
        cap_slot=int(all(right[k] for k in "AB" if k!=key))
        cap_arms=max(v["packet"] for v in r["scores"].values())
        cap_without=max(r["scores"][s]["packet"] for s in ("base","extend","self"))
        cleared={**base,**({key:[]} if key else {})}
        clear_score=score(cleared,g)
        delivered=r["scores"][pick(r,p)]["packet"]
        assert cap_any>=cap_slot>=cap_arms>=delivered and cap_arms>=cap_without
        buckets=losses.setdefault(m["phase"],Counter())
        buckets.update(dict(both_wrong=1-cap_any,wrong_slot=cap_any-cap_slot,
                            no_reader_solved=cap_slot-cap_arms,policy_missed=cap_arms-delivered,
                            delivered=delivered,unique_blind=cap_arms-cap_without,
                            unique_after_free_clear=max(0,cap_arms-max(cap_without,clear_score["packet"]))))
        calls.extend(r["calls"].values())
        totals=tables.setdefault(m["phase"],{})
        tc=totals.setdefault("clear_diagnostic",Counter())
        tc.update(clear_score)
        tc["n"]+=1
        tc["calls"]+=1
        tc["tokens"]+=r["calls"]["base"].get("tokens") or 0
        tc["rescued"]+=clear_score["packet"]>r["scores"]["base"]["packet"]
        tc["spoiled"]+=clear_score["packet"]<r["scores"]["base"]["packet"]
        for name,arm in {**{a:a for a in ARMS},"policy":pick(r,p),"best_no_blind":pick(r,simple)}.items():
            t=totals.setdefault(name,Counter())
            t.update(r["scores"][arm])
            t["n"]+=1
            t["rescued"]+=r["scores"][arm]["packet"]>r["scores"]["base"]["packet"]
            t["spoiled"]+=r["scores"][arm]["packet"]<r["scores"]["base"]["packet"]
            if key: t.update(delta(base[key],a[arm][key],g[key]))
            path=["base"]+([arm] if key and arm in ("self","blind") else [])
            t["calls"]+=len(path)
            t["tokens"]+=sum(r["calls"][k].get("tokens") or 0 for k in path)
            t["unmetered"]+=sum(r["calls"][k].get("tokens") is None for k in path)
        cases.append(dict(meeting=m["meeting"],phase=m["phase"],key=key,group=group(r),gold=g.get(key),
            base=base.get(key),self=a["self"].get(key),blind=a["blind"].get(key)))
    for bundle in tables.values():
        for t in bundle.values(): t["f1"]/=t["n"]
    return dict(policy=p,no_blind=simple,tables=tables,cases=cases,error_partition=losses,
        raw_vs_processed_answerability_mismatches=mismatches,
        physical_calls=len(calls),tokens=sum(c.get("tokens") or 0 for c in calls),
        unmetered=sum(c.get("tokens") is None for c in calls))


if __name__=="__main__":
    print(json.dumps(audit(json.loads(Path(sys.argv[1]).read_bytes())),indent=2))
