"""Replay the frozen policy, rescore every complete draft, and retain paired errors."""
import argparse
import json
from pathlib import Path

from .demo2_agenda_preflight import ARMS, predict, schedule, score, write


def audit(root):
    freeze = json.loads((root/"freeze.json").read_bytes())
    tasks, index = freeze["spec"]["tasks"], {}
    for rec in freeze["spec"]["records"]:
        index.setdefault(rec["topic"], set()).add(rec["packet"])
    keys = [t["id"] for t in tasks]
    expected = {k:predict(t["fields"],index) for k,t in zip(keys,tasks,strict=True)}
    order = schedule(tasks,expected)
    if len(set(keys)) != len(keys) or expected != freeze["choices"] or list(map(tuple, freeze["order"])) != order:
        raise ValueError("Frozen policy or execution order does not replay")
    rows, detail = {}, []
    for key,t in zip(keys,tasks,strict=True):
        for a in (*ARMS,"direct"):
            r = json.loads((root/f"{key}-{a}.json").read_bytes())
            seq = order.index((key, "full_history" if a=="direct" else a))+1
            if (r["task"],r["arm"],r["seq"]) != (key,a,seq) or r["score"] != score(t,r["answer"]):
                raise ValueError("Draft identity, position or score mismatch")
            rows[key,a]=r
        if rows[key,"direct"]["calls"] != rows[key,"full_history"]["calls"][:1]:
            raise ValueError("First draft must reuse the original call")
        detail.append(dict(task=key, chosen=expected[key]["route"], reason=expected[key]["reason"],
            outcomes={a:rows[key,a]["score"]["passed"] for a in (*ARMS,"direct")}))
    def tally(assigned):
        selected = [rows[k,a] for k,a in zip(keys,assigned,strict=True)]
        calls = [c for r in selected for c in r["calls"]]
        observed = [c.get("tokens") for c in calls]
        return dict(delivered=sum(r["score"]["passed"] for r in selected), calls=len(calls),
            values_correct=sum(all(r["score"]["values"].values()) and r["score"]["exact_fields"] for r in selected),
            tokens=sum(observed) if all(type(n) is int and n>0 for n in observed) else None)
    selected = [expected[k]["route"] for k in keys]
    totals = {a:tally([a]*len(keys)) for a in (*ARMS,"direct")}
    totals["locked"] = tally(selected)
    pairs = {}
    for a in (*ARMS,"direct"):
        delta=[int(rows[k,p]["score"]["passed"])-int(rows[k,a]["score"]["passed"]) for k,p in zip(keys,selected,strict=True)]
        pairs[a]=dict(rescued=delta.count(1), spoiled=delta.count(-1), net=sum(delta))
    return dict(model=freeze["model"], per_task=detail, totals=totals, locked_vs=pairs,
                hindsight_possible=sum(any(r["outcomes"].values()) for r in detail),
                requests_excluding_reused_drafts=sum(totals[a]["calls"] for a in ARMS))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipts",type=Path)
    p.add_argument("new_report",type=Path)
    args=p.parse_args()
    write(args.new_report,audit(args.receipts))
