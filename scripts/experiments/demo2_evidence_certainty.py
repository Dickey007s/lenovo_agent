"""Finite, explicitly closed office rules: certify invariance or exhibit indistinguishable worlds."""
import argparse
from itertools import combinations, product
from pathlib import Path

from . import demo2_office_edits as study

FLAGS=("标准外设","禁研发软件","禁设计软件","共享工位")
PHRASES=("仅配标准外设","不开通研发权限","不开通设计软件权限","共享工位")


def worlds(role):
    if role not in study.ROLES.values(): raise ValueError(role)
    for vals in product((False,True),repeat=len(FLAGS)):
        bits=dict(zip(FLAGS,vals))
        software=study.GENERIC[:]
        if role=="设计" and not bits["禁设计软件"]: software+=study.DESIGN
        if role=="研发" and not bits["禁研发软件"]: software+=["GitHub Enterprise","Linear","AWS Console","Sentry"]
        yield {"facts":bits,"out":{"软件权限空间":software,"独立工位":"是" if role!="运营" and not bits["共享工位"] else "否"}}


def proof(ws,field,closed):
    if not closed or not ws: return {"status":"unknown_domain"}
    if any(set(w["facts"])!=set(ws[0]["facts"]) for w in ws): raise ValueError("different world schemas")
    disagree=[(a,b) for a,b in combinations(ws,2) if a["out"][field]!=b["out"][field]]
    if not disagree: return {"status":"invariant","value":ws[0]["out"][field],"worlds":len(ws)}
    keys=tuple(ws[0]["facts"])
    separators=[]
    for size in range(1,len(keys)+1):
        for candidate in combinations(keys,size):
            if any(set(s)<=set(candidate) for s in separators): continue
            if all(any(a["facts"][k]!=b["facts"][k] for k in candidate) for a,b in disagree):
                separators.append(candidate)
    a,b=min(disagree,key=lambda pair:sum(pair[0]["facts"][k]!=pair[1]["facts"][k] for k in keys))
    return {"status":"needs_information","witness":[{**w["facts"],"value":w["out"][field]} for w in (a,b)],
            "minimal_distinguishing_facts":separators}


def gain(ws,reveal,fields):
    """Guaranteed extra exact columns, without inventing probabilities for exception notes."""
    if not ws: raise ValueError("no possible worlds")
    def settled(group): return sum(all(w["out"][f]==group[0]["out"][f] for w in group) for f in fields)
    groups={}
    for w in ws: groups.setdefault(tuple(w["facts"][k] for k in reveal),[]).append(w)
    return min(map(settled,groups.values()))-settled(ws)


def run():
    hashes,cases=study.inputs()
    c=cases["roster_original"]
    fields=("软件权限空间","独立工位")
    result={}
    for i,role in study.ROLES.items():
        ws=list(worlds(role))
        rec=c["sources"][f"R{i}"]
        notes=set(rec["特殊备注"].split("、"))-{""}
        assert notes<=set(PHRASES)
        actual=next(w for w in ws if all(w["facts"][k]==(text in notes) for k,text in zip(FLAGS,PHRASES)))
        for f in fields: assert study.equivalent(actual["out"][f],c["gold"][f"R{i}.{f}"])
        result[f"R{i}"]=dict(role=role,world_count=len(ws),hidden_note={f:proof(ws,f,True) for f in fields},
                unknown_domain={f:proof(ws,f,False) for f in fields},
                guaranteed_new_fields={**{k:gain(ws,[k],fields) for k in FLAGS},"整条备注":gain(ws,FLAGS,fields),
                "仅重复相同资料":gain(ws,[],fields)})
    return dict(scope="offline counterfactual; role verified; exception note hidden; four-flag closed domain is an explicit research assumption only; policy PDF and three complete archived rows checked, not 48 independent cases",
                source_hashes=hashes,records=result)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    a=p.parse_args()
    study.save(a.output,run())
