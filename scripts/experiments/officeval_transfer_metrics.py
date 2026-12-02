"""Compute paired policy quality and separate actual new calls from logical replay."""
import hashlib
import json
import sys
from pathlib import Path
from statistics import mean
from collections import Counter

BASE=Path("outputs/officeval-core20-20261124")
def read(p):
    return json.loads(p.read_bytes())

def audit(root):
    man=read(BASE/"single/manifest.json")
    keys=man["tasks"]
    assert len(keys)==len(set(keys))==20
    meta={r["id"]:r for r in man["metadata"]}
    triggered=[k for k in keys if read(BASE/"single"/k/"result.json")["status"]=="no_submission"]
    assert len(triggered)==15
    arms={a:BASE/a for a in ("single","self_contract","contract")}
    arms.update({p.parent.name:p.parent for p in sorted(root.glob("*/manifest.json"))})
    assert set(("cold_three","history_scout","history_mask","early_exit"))<=arms.keys()
    scores={}
    totals={}
    for arm,path in arms.items():
        assert read(path/"manifest.json")["tasks"]==keys
        rows={}
        new=Counter(); logical=Counter()
        def add(t,u):
            t.update(calls=1,hit=u["prompt_cache_hit_tokens"],miss=u["prompt_cache_miss_tokens"],output=u["completion_tokens"])
        for k in keys:
            rec=read(path/k/"result.json")
            grade=read(path/"grader"/(k+".json"))
            assert grade["execution"]==rec["status"] in ("no_submission","submitted")
            s=grade["normalized"]
            assert isinstance(s,(int,float)) and 0<=s<=1
            if arm!="single" and k not in triggered:
                assert rec["files"]==read(BASE/"single"/k/"result.json")["files"]
            for fn,digest in rec["files"].items():
                assert hashlib.sha256((path/k/"delivery"/fn).read_bytes()).hexdigest()==digest
            for p in (path/k).glob("step-*.json"):
                u=read(p)["usage"]
                add(new,u); add(logical,u)
            if (path/k/"shared-scout.json").exists():
                scout=read(path/k/"shared-scout.json")
                original=(BASE/"contract"/k/"step-1.json").read_bytes()
                assert hashlib.sha256(original).hexdigest()==scout["sha256"]
                add(logical,scout["logical_usage"])
            if arm=="early_exit":
                for i in range(1,1+rec["logical_prefix_calls"]):
                    add(logical,read(BASE/"self_contract"/k/f"step-{i}.json")["usage"])
            rows[k]=dict(s=s,submitted=rec["status"]=="submitted",usable=bool((grade.get("official") or {}).get("dim1_pass")))
        def perf(w):
            return 100*sum(rows[k]["s"]*w[k] for k in keys)/sum(w.values())
        def usage(t):
            return {**dict(t), "est_low_cny":(.15*t["hit"]+4.5*t["miss"]+13.5*t["output"])/1e6}
        totals[arm]=dict(mean=perf(dict.fromkeys(keys,1)),triggered_mean=100*mean(rows[k]["s"] for k in triggered),
            time=perf({k:meta[k]["human_labor_time"] for k in keys}),price=perf({k:meta[k]["task_price_proxy"] for k in keys}),
            submitted=sum(v["submitted"] for v in rows.values()),usable=sum(v["usable"] for v in rows.values()),
            logical_usage=usage(logical),new_usage_at_original_run=usage(new))
        scores[arm]=rows
    comparisons={}
    for a,b in (("self_contract","cold_three"),("history_scout","contract"),("history_scout","self_contract"),
              ("history_scout","history_mask"),("contract","cold_three"),("early_exit","self_contract")):
        by={k:100*(scores[a][k]["s"]-scores[b][k]["s"]) for k in keys}
        comparisons[f"{a} - {b}"]=dict(delta=mean(by.values()),trigger_delta=mean(by[k] for k in triggered),
            wins=sum(v>1e-8 for v in by.values()),losses=sum(v< -1e-8 for v in by.values()),ties=sum(abs(v)<=1e-8 for v in by.values()),
            by_task=by)
    return dict(scope="20 nonrandom development tasks; 15 triggered; single draw per generation; not deployment or human savings",model=man["model"],
        dataset=man["dataset_revision"],triggered=triggered,arms=totals,contrasts=comparisons,scores=scores)

if __name__=="__main__":
    results=audit(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("x",encoding="utf8") as f:
        json.dump(results,f,ensure_ascii=False,indent=2)
