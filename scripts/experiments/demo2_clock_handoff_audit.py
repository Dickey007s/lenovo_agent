"""Post-hoc component swap: keep published grades; test source layout and edit-scope effects."""
import argparse
from itertools import product
import json
from pathlib import Path
import re

from .demo2_clock_binding import combine
from .demo2_clock_review import grade, inputs, write


def resolve_emphasis(quote, source):
    if not isinstance(quote,str) or not quote:
        return None
    if quote in source:
        return quote if source.count(quote)==1 else None
    hits=[]
    for line in source.splitlines():
        if "`" in line:
            continue
        strong=list(re.finditer(r"(?<!\*)\*\*([^*\n]+)\*\*(?!\*)",line))
        hidden={i for m in strong for i in (m.start(),m.start()+1,m.end()-2,m.end()-1)}
        if not hidden:
            continue
        pos=[i for i in range(len(line)) if i not in hidden]
        visible="".join(line[i] for i in pos)
        for start in range(len(visible)):
            if visible.startswith(quote,start):
                hits.append(line[pos[start]:pos[start+len(quote)-1]+1])
    return hits[0] if len(hits)==1 else None


def inspect(folder):
    source,drafts=inputs()
    totals={}
    observations=[]
    for i,d in enumerate(drafts,1):
        r=json.loads((folder/f"draft-{i}.json").read_bytes())
        calls=r["calls"]
        j=calls["joint"]["result"] or {}
        e={"joint":j.get("evidence"),**{k:calls[k+"_e"]["result"] for k in ("shared","separated")}}
        c={"joint":j.get("claims"),**{k:calls[k+"_c"]["result"] for k in ("shared","separated")}}
        counts={}
        for k,ev in e.items():
            counts[k]=[]
            if not isinstance(ev,dict):
                continue
            ev={row:cell.copy() if isinstance(cell,dict) else cell for row,cell in ev.items()}
            for row,cell in ev.items():
                if isinstance(cell,dict) and cell.get("ref") in source:
                    before=cell.get("quote")
                    after=resolve_emphasis(before,source[cell["ref"]])
                    if after is not None and before!=after:
                        cell["quote"]=after
                        counts[k].append(row)
            e[k]=ev
        observations.append(dict(draft=i,restored=counts))
        for a,b in product(e,c):
            score=grade(combine(e[a],c[b],d["rows"],source),d)
            key=a+"+"+b
            t=totals.setdefault(key,dict(whole=0,invalid=0,correct_target=0,clean_drafts_spoiled=0))
            t["whole"]+=score["passed"]
            t["invalid"]+=not score["valid"]
            if "isolated" in d["origins"]:
                t["correct_target"]+=score["valid"] and score["per_row"]["C"]
            else:
                t["clean_drafts_spoiled"]+=score["valid"] and not score["passed"]
    return dict(scope="diagnostic layout-only normalization and offline swaps; no new calls or credited policy",repairs=observations,swaps=totals)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    write(a.output,inspect(a.folder))
