"""Rebuild all route decisions and scores from the original HTML and immutable call receipts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from . import demo2_minutes_obligations as trial


def audit(source,folder):
    read=lambda p:json.loads(p.read_bytes())
    hashfile=lambda p:sha256(p.read_bytes()).hexdigest()
    freeze=read(folder/"freeze.json")
    if freeze["code_sha"]!=hashfile(Path(trial.__file__)) or freeze["spec_sha"]!=hashfile(trial.SPEC):
        raise ValueError("frozen protocol changed")
    counts={};bad=[];cells=[];triggers=[];npaid=0;usage=0;comparisons={}
    for case in read(trial.SPEC):
        day=case["day"]
        if freeze["pages"][day]!=hashfile(source/(day+".html")): raise ValueError("page drift")
        for i,v in enumerate(trial.VARIANTS):
            sub=folder/f"{day}-{i}"
            record=read(sub/"result.json");rows=trial.packet(case,source,v);fields=case["fields"]
            calls={p.stem:read(p) for p in sub.glob("*.json") if p.name!="result.json"}
            npaid+=len(calls);usage+=sum(c["receipt"]["tokens"] for c in calls.values())
            raw=lambda k:calls[k]["output"]
            work,targets=trial.residual(fields,rows,raw("first"))
            if targets:triggers.append([day,v,targets])
            expected={"direct":raw("first"),"rule_only":work}
            paths={"direct":["first"],"rule_only":["first"]}
            for arm in ("self","blind"):
                expected[arm]=raw(arm);paths[arm]=["first",arm]
                name="target_"+arm
                expected[name]=work;paths[name]=["first"]
                if targets:
                    key=arm if targets==list(fields) else name
                    patch=raw(key)
                    complete=isinstance(patch,dict) and set(patch)==set(targets)
                    expected[name]={**work,**{f:(patch[f] if complete else None) for f in targets}}
                    paths[name]=["first",key]
            if (list(rows)!=record["rows"] or targets!=record["targets"] or expected!=record["outputs"]
                    or paths!=record["paths"] or set(calls)!={k for p in paths.values() for k in p}):
                raise ValueError("routing/receipt drift")
            for arm,out in expected.items():
                score=trial.score(case,rows,out)
                if score!=record["scores"][arm]:raise ValueError("score drift")
                for name in ("all","complete" if i==0 else "masked"):
                    c=counts.setdefault(arm,{}).setdefault(name,Counter())
                    c.update(dict(tasks=1,whole=int(score["whole"]),calls=len(paths[arm]),
                        tokens=sum(calls[n]["receipt"]["tokens"] for n in paths[arm]),
                        value=sum(r["value"] for r in score["checks"].values()),
                        unsupported=sum(r["unsupported"] for r in score["checks"].values()),
                        false_stop=sum(r["false_stop"] for r in score["checks"].values())))
                if not score["whole"]:
                    bad.append(dict(day=day,variant=v,arm=arm,checks=score["checks"],out=out))
                cells.append([day,v,arm,int(score["whole"])])
            for arm,base in (("blind","self"),("target_blind","target_self"),("target_blind","rule_only"),("rule_only","direct")):
                a,b=[record["scores"][k]["whole"] for k in (arm,base)]
                c=comparisons.setdefault(f"{arm}-{base}",Counter())
                c.update(dict(rescued=int(a and not b),spoiled=int(b and not a),unchanged=int(a==b)))
    return dict(meetings=3,paid_calls=npaid,paid_tokens=usage,triggered=triggers,
        metrics=counts,paired=comparisons,rows=cells,failed=bad,
        limits="Controlled excerpts. Gold is per meeting; two masks are counterfactual diagnostic tests, not independent office meetings.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("source","run","out","zip"):parser.add_argument(key,type=Path)
    a=parser.parse_args();result=audit(a.source,a.run);trial.save(a.out,result)
    with ZipFile(a.zip,"x",compression=ZIP_DEFLATED) as z:
        for p in sorted(a.run.rglob("*.json")):z.write(p,p.relative_to(a.run))
        for p in (trial.SPEC,Path(trial.__file__),Path(__file__),a.out):z.write(p,p.name)
    print(json.dumps({k:result[k] for k in ("paid_calls","paid_tokens","triggered","paired")},ensure_ascii=False))
