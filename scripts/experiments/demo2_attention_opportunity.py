"""Finite-list opportunity, not a model of human revision: exact uniform tie-breaking at equal quota."""
import argparse
from fractions import Fraction
from hashlib import sha256
from math import comb
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .demo2_attention_notice import ARCHIVE, FIELDS, SEED, archive_cases, schedule
from .demo2_long_document import save
from .demo2_notice_scope import assess, scope


def opportunities(labels, nominated, quota):
    n=len(labels); ds=set(nominated); m=len(ds)
    if not n or type(quota) is not int or not 0<=quota<=n or not ds<=labels.keys():
        raise ValueError("incompatible population, quota, or nominees")
    inside=Fraction(min(quota,m),m) if m else Fraction(0)
    outside=Fraction(max(quota-m,0),n-m) if m<n else Fraction(0)
    base=Fraction(quota,n)
    result={}
    for label in sorted(set(labels.values())):
        ids=[i for i in labels if labels[i]==label]
        a=sum((inside if i in ds else outside for i in ids),Fraction(0))
        b=len(ids)*base
        result[label]=dict(policy=a,random=b,difference=a-b)
    # Coupled priority: both arms see the same uniformly shuffled list before promotion.
    unchanged=Fraction(comb(n-m,quota-m) if m<=quota else comb(m,quota),comb(n,quota))
    return result,unchanged


def classify(before):
    if not before["value"]:
        return "wrong_value"
    return "correct" if before["references"] else "citation_only"


def audit(folder):
    read=lambda f:json.loads((folder/f).read_bytes())
    cases=archive_cases(); freeze=read("freeze.json")
    if freeze["source"]!=sha256(ARCHIVE.read_bytes()).hexdigest() or freeze["seed"]!=SEED:
        raise ValueError("locked draft or seed changed")
    rr={c["id"]:read(c["id"]+".json") for c in cases}
    plan=schedule(cases,{k:v["out"] for k,v in rr.items()})
    if plan!=read("selection.json"):
        raise ValueError("selection mismatch")
    labels={}; unsafe=0
    for c in cases:
        checked=assess(c["draft"],c["gold"],c["sources"],scope(c["sources"],c["round"],c["asof"]))["cells"]
        for f in FIELDS:
            labels[c["id"]+"/"+f]=classify(checked[f])
            unsafe+=int(checked[f]["guess"])
    exact,p_same=opportunities(labels,plan["disputed"],2)
    return dict(scope="one Chinese project; three dated excerpts, not three independent projects",
        selection=plan,labels=labels,unsupported_definite_values=unsafe,
        exact={label:{k:str(v) for k,v in vals.items()} for label,vals in exact.items()},
        probability_same_with_shared_random_priority=str(p_same),
        calls=len(rr),tokens=sum(r["receipt"].get("tokens",0) for r in rr.values()),
        receipts_with_usage=sum(isinstance(r["receipt"].get("tokens"),int) for r in rr.values()),
        corrected_human_outcomes=None,admit_original_ab=plan["distinct"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("folder","new_json","new_zip"):
        p.add_argument(k,type=Path)
    a=p.parse_args();result=audit(a.folder)
    save(a.new_json,result)
    with ZipFile(a.new_zip,"x",ZIP_DEFLATED) as z:
        for f in sorted(a.folder.glob("*.json")):
            z.write(f,f.name)
