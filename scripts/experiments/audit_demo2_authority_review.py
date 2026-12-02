"""Offline rebuild and compact evidence archive. Exclude the full meeting text."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from . import demo2_authority_review as first
from . import demo2_authority_transfer as later


def load(p):
    return json.loads(p.read_bytes())


def parsed(raw):
    try:
        return json.loads(raw)
    except (TypeError,ValueError):
        return None


def audit(src, paired, follow):
    cost=Counter()
    by={}
    for d,module in [(paired,first),(follow,later)]:
        assert load(d/"freeze.json")["code_sha"]==sha256(Path(module.__file__).read_bytes()).hexdigest()
    def call(file,keys,material):
        data=load(file)
        rc=data["receipt"]
        cost["attempted"]+=1
        cost["http_failure"]+=int("error" in rc)
        cost["reported_tokens"]+=rc.get("tokens") or 0
        return first.valid(parsed(data["raw"]),keys,material)
    for org in ("asf","psf"):
        for masked in (False,True):
            p=paired/(org+("-no-vote" if masked else "-full"))
            design=first.DESIGN[org]
            doc={k:v for k,v in first.rows(src,org).items() if not masked or k!=design["vote"]}
            draft=call(p/"draft.json",first.QS[org],doc)
            for sub in sorted(x for x in p.iterdir() if x.is_dir()):
                data=load(sub/"scores.json")
                initial=dict(draft)
                key=data["target"]
                if sub.name=="seed-overclaim":
                    initial[key]=dict(status="approved",refs=design["bad_refs"])
                if sub.name=="seed-withhold":
                    initial[key]=dict(status="unproven",refs=[design["proposal"]])
                assert initial==data["initial"]
                for arm in ("draft","self","shown","blind"):
                    r=initial if arm=="draft" else first.patch(initial,call(sub/(arm+".json"),[key],doc),key)
                    s=first.assess(r,org,masked)
                    assert s==data["scores"][arm]
                    counter=by.setdefault("natural" if sub.name=="natural" else "seeded",{}).setdefault(arm,Counter())
                    counter["n"]+=1
                    counter["deliverable"]+=int(all(x["strict"] for x in s.values()))
                    counter["false_approval"]+=sum(x["false_approval"] for x in s.values())
                    counter["explicit_wrong_withholding"]+=sum(x["missed_approval"] for k,x in s.items() if k in r)
                    counter["target_unusable"]+=int(key not in r)
    doc=later.load_dec(src)
    joint={**first.rows(src,"psf"),**doc}
    for file in sorted(follow.glob("*-*.json")):
        data=load(file)
        v=call(file,["rome"],joint).get("rome",{})
        assert v==data["cell"] and data["strict"]==later.correct(v)
        counter=by.setdefault("december",{}).setdefault(data["arm"],Counter())
        counter["n"]+=1
        counter["actor_correct"]+=int(v.get("status")=="other_body")
        counter["deliverable"]+=int(later.correct(v))
    f=load(follow/"fixed.json")
    assert f["rome"]==later.certificate(doc,"Django Girls Rome") and later.correct(f["rome"])
    assert f["no_rome_vote"]==later.certificate({k:v for k,v in doc.items() if k!="D499"},"Django Girls Rome") is None
    return dict(counts=by,cost=cost,certificate=f)


def archive(dest,paired,follow,summary):
    with ZipFile(dest,"x",ZIP_DEFLATED) as z:
        for base in (paired,follow):
            for f in sorted(base.rglob("*.json")):
                name=str(Path(base.name)/f.relative_to(base)).replace("\\","/")
                if f.name=="freeze.json":
                    meta=load(f)
                    for k in ("rows","docs"):
                        if k in meta:
                            meta[k+"_sha256"]=sha256(json.dumps(meta.pop(k),sort_keys=True).encode()).hexdigest()
                    z.writestr(name,json.dumps(meta,ensure_ascii=False,indent=2))
                else:
                    z.write(f,name)
        for module in (first,later):
            z.write(module.__file__,Path(module.__file__).name)
        z.write(__file__,Path(__file__).name)
        z.writestr("summary.json",json.dumps(summary,ensure_ascii=False,indent=2))
    with ZipFile(dest) as z:
        assert z.testzip() is None


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for fld in ("src","paired","follow"):
        p.add_argument(fld,type=Path)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    s=audit(a.src,a.paired,a.follow)
    print(json.dumps(s,indent=2))
    if a.archive:
        archive(a.archive,a.paired,a.follow,s)
