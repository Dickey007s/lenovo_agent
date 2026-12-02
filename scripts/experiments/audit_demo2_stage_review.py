"""Recompute the three source facts and check the live boundary without rerunning models."""
import argparse
import json
from pathlib import Path

from .demo2_workbook_certificate import HEADERS, certificate, rows


def load(p):
    return json.loads(p.read_bytes())


def audit(out):
    frozen=load(out/"freeze.json")
    split=load(out/"split.json")
    start=load(out/"start.json")
    run=load(out/"server-audit.json")
    ui=load(out/"ui-audit.json")
    assert split["http"]==200 and split["result"]["method"]=="model"
    data=split["result"]
    assert (len(data["todos"]),len(data["deferred_checks"]),len(data["human_followups"]))==(2,1,1)
    note,=data["human_followups"]
    assert len(note["quotes"])==2 and all(frozen["minutes"].count(q)==1 for q in note["quotes"])
    assert run["posts"]==["/v1/harness/minutes/split","/v1/harness/runs","/v1/harness/runs"]
    assert len({r["task"] for r in start})==2 and all(r["http"]==202 for r in start)
    for r in start:
        p=r["request"]
        assert p["execution_policy"]=="automatic_readonly" and p["output_preference"]=="analysis_only"
        assert "action" not in p and not p.get("simulated")
    assert sorted(t["instruction"] for t in data["todos"])==sorted(r["request"]["instruction"] for r in start)
    sources=[load(out/f"source-{i}.json") for i in range(3)]
    assert all(p["security"]["integrity_verified"] for p in sources)
    assert [s["file_ref"] for s in sources]==[frozen["refs"][n] for n in frozen["files"]]
    doc_line=sources[0]["text"].splitlines()[frozen["criteria"]["hr"]["row"]-1]
    expected=frozen["criteria"]["hr"]["text"]
    assert expected in doc_line
    certs={k:certificate(rows(sources[1 if i<3 else 2]),k) for i,k in enumerate(HEADERS)}
    assert [c["value"] for c in certs.values()]==["10","9","有条件通过","兼容问题","通过"]
    compact={}
    for item in run["audit"]:
        s=load(out/(item["key"]+"-snapshot.json"))
        assert item["id"]==s["run_id"] and s["status"]==item["status"]
        assert item.get("delegated")==s.get("workflow",{}).get("state",{}).get("delegated_count")
        assert item.get("mode")==s.get("topology_admission",{}).get("mode")
        compact[item["key"]]=dict(runtime=item,findings=[{
            "fact":f.get("fact_summary"),"detail":f.get("detail"),"anchors":[
                [a["file_ref"],a["start"],a["end"]] for a in f.get("evidence_anchors",[])]}
            for f in (s.get("result") or {}).get("findings",[])])
    assert ui["domFits"]
    return {"projection":ui,"evidence":{"hr":doc_line,**certs},"observed":compact}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.path),ensure_ascii=False,indent=2))
