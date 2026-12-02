"""Independently reconstruct the preselected policy, paired outcomes and ceiling comparisons."""
import argparse
import hashlib
import json
from pathlib import Path

import httpx

from .demo2_public_graph_holdout import CAP, GRAPHS, PRIOR, Minutes, digest, pack, passing, prereg, verdict


def read(p):
    return json.loads(p.read_bytes())


def audit(root):
    freeze, locked = read(root/"freeze.json"), read(root/"locked-decisions.json")
    tasks=freeze["spec"]["tasks"]
    assert set(locked)=={t["id"] for t in tasks} and freeze["cap"]==CAP
    prior=read(PRIOR)
    assert freeze["prior"]==digest(prior)
    assert (freeze["plans"],freeze["bounds"])==prereg(tasks,prior)
    sources={}
    for meet,meta in freeze["source"].items():
        data=httpx.get(meta["url"],follow_redirects=True,timeout=25).raise_for_status().content
        assert hashlib.sha256(data).hexdigest()==meta["sha256"]
        p=Minutes()
        p.feed(data.decode("utf8"));p.close()
        assert digest(pack(p))==meta["packets_digest"] and len(p.rows)==meta["paragraphs"]
        sources[meet]=p.rows
    counts={}
    details=[]
    actual=[]
    for t in tasks:
        q=t["id"]
        row=read(root/(q+".json"))
        paths={"CC":["cards"],"self":["cards","review","revise"],"NN":["a","b_NN","merge_NN"],"serial":["a","b_serial","merge_serial"]}
        actual.extend([locked[q]["receipt"],*row["calls"].values()])
        choices={**{g:g for g in GRAPHS},"selector":freeze["plans"][q],"difficulty":freeze["difficulty"][q],"task_router":locked[q]["graph"]}
        best=max(int(row["policies"][g]["passed"]) for g in GRAPHS)
        for policy,arm in choices.items():
            route=row["policies"][policy]
            extra=[locked[q]["receipt"]] if policy=="task_router" else []
            sc=verdict(row["answers"].get(arm),dict(t,sources=sources[t["meeting"]]))
            if arm is not None: assert sc==row["scores"][arm]
            receipts=extra+[row["calls"][k] for k in paths.get(arm,[]) if k in row["calls"]]
            assert route==dict(graph=arm,**passing(sc,receipts))
            assert route["tokens"] is not None,"missing usage: report separately rather than imputing"
            c=counts.setdefault(policy,dict(passed=0,all_values=0,strict_schema=0,regret=0,rescues_over_CC=0,losses_over_CC=0,calls=0,tokens=0))
            c["passed"]+=route["passed"]
            c["all_values"]+=int(all(sc["values"]))
            c["strict_schema"]+=sc["schema"]
            c["regret"]+=best-int(route["passed"])
            cc=row["policies"]["CC"]["passed"]
            c["rescues_over_CC"]+=int(not cc and route["passed"])
            c["losses_over_CC"]+=int(cc and not route["passed"])
            for key in ["calls","tokens"]: c[key]+=route[key]
        details.append(dict(task=q,meeting=t["meeting"],executions=row["policies"],scores=row["scores"],
                            failed_fields={g:[f for f,b in zip(t["fields"],s["fields"],strict=True) if not b] for g,s in row["scores"].items()}))
    return dict(scope="whole main-body holdout; one group, two distinct meeting dates; fixed researcher-defined review tasks",
                model=freeze["model"],meetings=freeze["source"],cap=CAP,prior_bounds=freeze["bounds"],totals=counts,
                actual_calls=len(actual),actual_tokens=sum(c["tokens"] for c in actual),details=details)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("dest",type=Path)
    args=parser.parse_args()
    result=audit(args.archive)
    with args.dest.open("x",encoding="utf8") as stream: json.dump(result,stream,ensure_ascii=False,indent=2)
    print(result["actual_calls"],result["actual_tokens"],result["totals"])
