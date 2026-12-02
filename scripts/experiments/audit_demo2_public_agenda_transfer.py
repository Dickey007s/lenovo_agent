"""Offline replay from the frozen packet, with actual token usage (unknown stays unknown)."""
import argparse
from pathlib import Path

from . import demo2_public_agenda_transfer as study


def token_sum(calls):
    if any(type(r.get("tokens")) is not int or r["tokens"] < 0 for r in calls):
        return None
    return sum(r["tokens"] for r in calls)


def audit(root):
    read=study.replay.read
    freeze=read(root/"freeze.json")
    cases=freeze["cases"]
    if (cases!=read(study.CASES)["cases"] or freeze["protocol"]!=study.digest(study.PROTOCOL.read_text(encoding="utf-8"))
            or freeze["runner"]!=study.digest(Path(study.__file__).read_text(encoding="utf-8"))
            or freeze["prompts"]!=study.digest([study.old.SYSTEM, study.READ, study.FINAL, study.base.CRITIQUE, study.base.REVISE])):
        raise ValueError("changed frozen inputs")
    preds, drafts, per_case = {}, {}, {}
    for c in cases:
        k=c["id"]
        preds[k]={v:read(root/f"{k}-{v}.json") for v in study.VIEWS}
        drafts[k]={a:read(root/f"{k}-{a}.json") for a in study.base.ARMS}
        grades={}
        for arm,row in drafts[k].items():
            s=study.assess(c,row["output"])
            if s!=row["score"]:
                raise ValueError("score differs from draft")
            grades[arm]=dict(passed=s["deliverable"],all_values=all(x["value_ok"] for x in s["cells"]),
                             calls=len(row["calls"]),tokens=token_sum(row["calls"]))
        per_case[k]=grades
    views=study.summarize(cases,preds,drafts)
    if views!=read(root/"summary.json"):
        raise ValueError("offline selection differs from frozen summary")
    for v,x in views.items():
        selected=[call for r in x["records"] for call in drafts[r["family"]][r["arm"]]["calls"]]
        router=[p[v] for p in preds.values()]
        x.update(router_calls=len(router), router_tokens=token_sum(router),selected_pipeline_tokens=token_sum(router+selected))
    return dict(model=freeze["model"], cases=per_case, views=views)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet_directory",type=Path)
    p.add_argument("new_report",type=Path)
    a=p.parse_args()
    study.replay.write(a.new_report,audit(a.packet_directory))
