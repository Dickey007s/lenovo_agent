"""Cross-check scores, generation costs, ties and provenance across all three stages."""
import argparse
import json
from pathlib import Path

from .demo2_message_credit import COALITIONS, credit, digest, verdict


def audit(primary, cards, hybrids):
    def read(p): return json.loads(p.read_bytes())
    freeze=read(primary/"freeze.json")
    assert read(cards/"freeze.json")["original_digest"]==digest(freeze)
    assert read(hybrids/"freeze.json")["cards"]==cards.name
    rows=[]
    all_cost={}
    for cid,rep in freeze["order"]:
        one,two,three=[read(p/f"{cid}.{rep}.json") for p in (primary,cards,hybrids)]
        assert two["original_digest"]==digest(one)
        assert all(r["case"]==cid and r["rep"]==rep for r in [one,two,three])
        c=next(c for c in freeze["spec"]["cases"] if c["id"]==cid)
        scores={a:verdict(v,c) for a,v in one["answers"].items()}
        assert scores==one["scores"]
        assert all(two["routes"][a]["strict"]==v for a,v in scores.items())
        for a,k in [("CC","cards"),("NN","AB")]:
            assert three["scores"][a]==two["routes"][k]["strict"]
        for a,v in three["hybrids"].items():
            assert three["scores"][a]==verdict(v["answer"],c)
        route={**scores,**three["scores"]}
        assert set(route)=={*COALITIONS,"self","CC","NN","NC","CN"}
        costs={**one["route_tokens"],**three["tokens"]}
        for a,t in costs.items(): all_cost[a]=all_cost.get(a,0)+t
        calls=list(one["calls"].values())+[two["card_receipt"]]+[h["receipt"] for h in three["hybrids"].values()]
        assert len(calls)==13 and all(r.get("tokens",0)>0 and not r.get("error") for r in calls)
        p={k:int(v["passed"]) for k,v in three["scores"].items()}
        assert all(v["schema"] for v in three["scores"].values())
        a=(p["NC"]-p["CC"]+p["NN"]-p["CN"])/2
        b=(p["CN"]-p["CC"]+p["NN"]-p["NC"])/2
        assert three["credit"]==dict(A=a,B=b,interaction=p["NN"]-p["NC"]-p["CN"]+p["CC"])
        rows.append(dict(case=cid,rep=rep,strict={k:v["passed"] for k,v in route.items()},
                         credit_vs_cards=three["credit"],valid_empty_ablation=one["valid_for_credit"],
                         calls=len(calls),actual_tokens=sum(r["tokens"] for r in calls)))
    return dict(model=freeze["model"],cases=len(set(r["case"] for r in rows)),repeated_pairs=len(rows),
                new_calls=sum(r["calls"] for r in rows),actual_tokens=sum(r["actual_tokens"] for r in rows),
                route_totals={k:dict(passed=sum(r["strict"][k] for r in rows),tokens=t) for k,t in all_cost.items()},
                rows=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("primary","cards","hybrids","dest"): p.add_argument(k,type=Path)
    a=p.parse_args()
    result=audit(a.primary,a.cards,a.hybrids)
    with a.dest.open("x",encoding="utf8") as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(result["model"],result["new_calls"],result["actual_tokens"])
