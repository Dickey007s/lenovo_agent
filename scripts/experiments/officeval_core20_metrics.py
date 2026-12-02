"""Audit complete paired panel scores; all economic weights are evaluation-only."""
import argparse
import json
import math
import random
from collections import Counter
from pathlib import Path

ARMS=("single","contract","self_contract","repair_proposal","witness_gate","repair_proposal_grounded","witness_gate_grounded","repair_proposal_carried","witness_gate_carried")
def read(p):
    return json.loads(p.read_text(encoding="utf8"))

def summarize(root):
    man=read(root/"single/manifest.json")
    keys=man["tasks"]
    assert len(keys)==len(set(keys))==20
    meta={r["id"]:r for r in man["metadata"]}
    rows={k:dict(meta[k]) for k in keys}
    totals={}
    def metric(s,w):
        return sum(v*t for v,t in zip(s,w))
    for arm in ARMS:
        path=root/arm
        assert read(path/"manifest.json")["tasks"]==keys
        calls=hit=miss=out=0
        for f in path.glob("officeval_*/step-*.json"):
            u=read(f)["usage"]
            calls+=1
            hit+=u["prompt_cache_hit_tokens"]
            miss+=u["prompt_cache_miss_tokens"]
            out+=u["completion_tokens"]
        total=dict(scored=0,submitted=0,usable=0,positive=0)
        for k in keys:
            grade=read(path/"grader"/(k+".json"))
            result=read(path/k/"result.json")
            assert grade["execution"]==result["status"] in ("submitted","no_submission")
            s=grade["normalized"]
            assert isinstance(s,(float,int)) and 0<=s<=1
            total["scored"]+=1
            total["submitted"]+=int(result["status"]=="submitted")
            total["usable"]+=int((grade.get("official") or {}).get("dim1_pass") is True)
            total["positive"]+=int(s>0)
            rows[k][arm]=s
        s=[r[arm] for r in rows.values()]
        h=[r["human_labor_time"] for r in rows.values()]
        p=[r["task_price_proxy"] for r in rows.values()]
        total.update(score_sum=sum(s),human_minutes_weighted=metric(s,h),price_cny_weighted=metric(s,p),
                     mean=100*sum(s)/len(s),time_percent=100*metric(s,h)/sum(h),price_percent=100*metric(s,p)/sum(p),
                     new_receipted_calls=calls,new_cache_tokens=hit,new_uncached_tokens=miss,new_output_tokens=out)
        totals[arm]=total
    pairs={}
    for a,b in (("single","self_contract"),("single","contract"),("self_contract","contract"),
                ("self_contract","witness_gate_grounded"),("repair_proposal_grounded","witness_gate_grounded"),
                ("self_contract","witness_gate_carried"),("repair_proposal_carried","witness_gate_carried")):
        d=[100*(r[b]-r[a]) for r in rows.values()]
        rng=random.Random(2411)
        bs=sorted(sum(rng.choices(d,k=len(d)))/len(d) for _ in range(10000))
        pos,neg=sum(v>1e-8 for v in d),sum(v< -1e-8 for v in d)
        pairs[f"{b} minus {a}"]=dict(delta=sum(d)/len(d),wins=pos,ties=len(d)-pos-neg,losses=neg,
            descriptive_bootstrap_interval=[bs[249],bs[9749]],
            exact_two_sided_sign_p=min(1,2*sum(math.comb(pos+neg,j) for j in range(min(pos,neg)+1))/2**(pos+neg)))
    witnesses={}
    for arm in ("repair_proposal","repair_proposal_grounded","repair_proposal_carried"):
        logs=[read(root/arm/k/"witness.json") for k in keys]
        witnesses[arm]=dict(reviewed=sum(x["trigger"] for x in logs),valid=sum(bool(x["before"]) for x in logs),
            observed_fail=sum(False in x["before"].values() for x in logs),changed_proposals=sum(x["proposed"] for x in logs),
            accepted=sum(x["accepted"] for x in logs))
    return dict(dataset=man["dataset_revision"],scope="nonrandom development panel, not the 100-task leaderboard",
                intents=Counter(r["operation_intent"] for r in rows.values()),domains=Counter(r["domain"] for r in rows.values()),
                total_minutes=sum(h),total_price_cny=sum(p),arms=totals,pairs=pairs,witnesses=witnesses,rows=list(rows.values()))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    with a.output.open("x",encoding="utf8") as f:
        json.dump(summarize(a.root),f,ensure_ascii=False,indent=2)
