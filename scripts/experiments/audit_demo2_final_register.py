"""Package paragraph-level observations; no transcript, private provider payload or human signature."""
import argparse
import json
from pathlib import Path

from .demo2_final_register import ORIGINAL, SHA, write


def check_row(r):
    def ids(refs):
        return sorted({q["positions"][0] for q in refs if len(q["positions"])==1})
    groups=[ids(qs) for qs in r.get("human",[])]
    tasks=[ids([c["anchor"]]) for c in r.get("candidates",[])]
    all_ids=set().union(*map(set,groups+tasks))
    return dict(status=r["http"],method=r.get("method"),human=groups,candidates=tasks,
        unlocated=sum(len(q["positions"])!=1 for qs in r.get("human",[]) for q in qs)
        +sum(len(c["anchor"]["positions"])!=1 for c in r.get("candidates",[])),
        new_assignment=bool(all_ids & {"a01","x160"}) and any(set(g)&{"a01","x160"} for g in groups),
        transfer_with_context=any({"x040","x043"}<=set(g) for g in groups),
        closed_tracker_source_in_list=bool(all_ids & {*ORIGINAL,"x054","x056"}))


def package(baseline, contrast, default):
    read=lambda p:json.loads(p.read_bytes())
    result={}
    for label,d in (("baseline",baseline),("controlled_comparison",contrast),("default_candidate_trial",default)):
        f=read(d/"freeze.json")
        if label!="controlled_comparison" and f["source_sha256"]!=SHA:
            raise ValueError("Source mismatch")
        data=[]
        for i,(a,b) in enumerate(f["order"],1):
            r=read(d/f"receipt-{i}.json")
            expected=(b,"model") if label=="controlled_comparison" else (a,b)
            if (r["condition"],r["requested"])!=expected or (
                label=="controlled_comparison" and (a!=r["arm"] or r["input_sha256"]!=f["input_sha256"][b])):
                raise ValueError("Unexpected receipt")
            data.append(dict(condition=r["condition"], arm=r.get("arm",r["requested"]), receipt=r, check=check_row(r)))
        result[label]=dict(freeze=f,rows=data)
    result["diagnostic"]=read(default/"diagnostic.json")
    result["previous_meeting"]=read(contrast/"previous-meeting.json")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("baseline","contrast","default","new_output"):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    write(args.new_output,package(args.baseline,args.contrast,args.default))
