"""Source-only comparator: locate the asked question, then take its next substantive reply."""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import re
import sys

from .demo2_field_deferral import CACHE, EXCLUDE, ROOT, choose, digest, grade, save, series, view

DEV=ROOT/"outputs/research/meetingqa-official-5e3d1fb-dev.json"
FILLERS={"mm","hmm","uh","um","mhm","okay thanks","thanks","thank you"}


def reply(r):
    q=r["question"].strip()
    turns=view(r)["turns"]
    hits=[(i,s.index(q)+len(q)) for i,s in turns.items() if s.count(q)==1]
    if len(hits)!=1: return [],"no_unique_question"
    i,after=hits[0]
    for j in range(i,min(i+5,len(turns))):
        s=turns[j]
        lo=after if j==i else 0
        # End at the next question; never attribute a reply to the following exchange.
        for m in re.finditer(r"[^.!?]+[.!?]*",s[lo:]):
            val=m.group().strip()
            if not val: continue
            if "?" in val: return [],"next_question"
            bare=" ".join(re.findall("[a-z0-9]+",val.lower()))
            if not bare or bare in FILLERS: continue
            start=lo+m.start()+len(m.group())-len(m.group().lstrip())
            return [[j,start,start+len(val)]],"same_turn" if j==i else "following_turn"
    return [],"no_reply"


def new_pairs(raw,previous):
    seen={series(t) for t,_ in previous}|EXCLUDE
    rows=json.loads(raw)["data"]
    result=[]
    for title in sorted({r["title"] for r in rows},key=lambda t:digest(["source-prior-fresh",t])):
        if series(title) in seen: continue
        eligible=sorted((r for r in rows if r["title"]==title and 6<=len(r["question"].split())<=35
            and len(r["context"].split())<=750),key=lambda r:digest(["source-prior-query",r["id"]]))
        if not eligible: continue
        first=eligible[0]
        b=next((r for r in eligible if r["question"]!=first["question"] and
                abs(int(r["id"].split("-")[-1])-int(first["id"].split("-")[-1]))>=25),None)
        if b:
            result.append((title,{"A":first,"B":b}))
            seen.add(series(title))
        if len(result)==8: break
    assert len(result)==8
    return result


def main(p):
    experiment=json.loads(Path(p).read_bytes())
    cal,test=choose(json.loads(CACHE.read_bytes())["data"])
    dev=DEV.read_bytes()
    fresh=new_pairs(dev,cal+test)
    out=ROOT/"outputs/research"/("demo2-reply-prior-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    out.mkdir()
    manifest=dict(program=digest(Path(__file__).read_text(encoding="utf8")),
        dev_sha=hashlib.sha256(dev).hexdigest(),role="post hoc on original cal/test; additional previously unused meeting series for source-only transfer, no new model calls",
        cases={mode:{t:[r["id"] for r in rs.values()] for t,rs in deck} for mode,deck in
               (("cal",cal),("test",test),("fresh",fresh))})
    save(out/"freeze.json",manifest)
    old={r["meeting"]:r for r in experiment["rows"]}
    scores=[]
    for mode,deck in (("cal",cal),("test",test),("fresh",fresh)):
        for t,rs in deck:
            for k,r in rs.items():
                tx=view(r)["turns"]
                spans,kind=reply(r)
                gold=r["answers"]["text"]
                g=grade(spans,tx,gold)
                models=old[t]["grade"][k] if t in old else {}
                scores.append(dict(phase=mode,meeting=t,key=k,source_id=r["id"],answerable=bool(gold),kind=kind,
                    spans=spans,prior=g,empty=grade([],tx,gold),model=models))
    save(out/"results.json",dict(freeze=manifest,fields=scores))
    print(out)
    for mode in ("cal","test","fresh"):
        rows=[r for r in scores if r["phase"]==mode]
        for route in ("prior","empty"):
            g=[r[route] for r in rows]
            print(mode,route,round(sum(s["f1"] for s in g)/len(g),4), {k:sum(s[k] for s in g) for k in ("false_fill","miss","exact")})


if __name__=="__main__": main(sys.argv[1])
