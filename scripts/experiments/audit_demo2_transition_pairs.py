"""Recompute policy totals and citation coverage from pinned sources and raw answers."""
import argparse
import hashlib
import json
from pathlib import Path

import httpx

from . import demo2_transition_pairs as study


def audit(directory):
    def read(name): return json.loads((directory/name).read_bytes())
    f=read("freeze.json")
    spec=f["spec"]
    assert spec==json.loads(study.SPEC.read_bytes())
    assert f["code"]==study.digest(Path(study.__file__).read_text(encoding="utf8"))
    dates={}
    for month,h in f["source_hashes"].items():
        url=f'https://raw.githubusercontent.com/python/steering-council/{spec["revision"]}/updates/{month}-steering-council-update.md'
        rr=httpx.get(url,timeout=25,follow_redirects=True)
        rr.raise_for_status()
        assert hashlib.sha256(rr.content).hexdigest()==h
        dates.update({d:study.packet(rr.content.decode("utf8"),d) for d in f["dates"] if d.startswith(month)})
    assert study.digest(dates)==f["packet_digest"]
    totals,details={},{}
    n_calls=n_tokens=0
    for task in spec["tasks"]:
        k=task["id"]
        row=read(k+".json")
        pp=[dates[d] for d in spec["pairs"][task["pair"]]]
        src={ref:line for p in pp for ref,line in p["rows"].items()}
        plan=study.choose(task["entities"],pp)
        assert plan==f["decisions"][k]
        hit={ref for w in plan["witnesses"] for side in ("older","newer") for ref in w[side]}
        groups=[set(g.split("|")) for _,gs,_ in task["gold"] for g in gs]
        n_calls+=len(row["calls"])
        n_tokens+=sum(v["tokens"] for v in row["calls"].values())
        details[k]={"chosen":plan["graph"],"source_rows":len(src),"witness":sorted(hit),
                    "required_groups_found":sum(bool(hit&g) for g in groups),"required_groups":len(groups)}
        for policy,g in {**{g:g for g in study.PATHS},"transition":plan["graph"]}.items():
            rc=[row["calls"][key] for key in study.PATHS[g]]
            n=sum(v["tokens"] for v in rc)
            assert all(v["tokens"]>0 and not v.get("error") for v in rc) and n<=f["cap"]
            s=study.score(row["answers"][g],task,src)
            assert {**s,"eligible":True,"tokens":n,"delivered":s["passed"]}==row["results"][g]
            base=study.score(row["answers"]["CC"],task,src)["passed"]
            tt=totals.setdefault(policy,dict(passed=0,calls=0,tokens=0,rescued=0,spoiled=0,critical=0,ungradable=0))
            for key,v in dict(passed=s["passed"],calls=len(rc),tokens=n,rescued=s["passed"] and not base,
                              spoiled=base and not s["passed"],critical=s["critical"] is True,ungradable=s["critical"] is None).items():
                tt[key]+=v
    return dict(totals=totals,tasks=details,actual_calls=n_calls,actual_tokens=n_tokens,source_hashes=f["source_hashes"],
                model=f["model"],scope=f["scope"])


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    stats=audit(a.directory)
    study.save(a.output,stats)
    print(json.dumps(stats,ensure_ascii=False,indent=2))
