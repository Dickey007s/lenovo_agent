"""Recompute the final structured replay and report sufficient vs minimal evidence."""
import argparse
import json
from pathlib import Path

from . import demo2_workbook_certificate as study


def audit(path):
    frozen = study.load(path/"freeze.json")
    by={}
    for name in ("full","missing-os-header"):
        parent=path/name
        truth=frozen["gold"].copy()
        data={t:{int(n):list(row) for n,row in rows.items()} for t,rows in frozen["tables"].items()}
        if name!="full":
            truth["firefox"]=dict(value=None,refs=[])
            data["compatibility"][3][8]=""
        fixed={"fields":{k:study.certificate(data[t],k) for t,keys in frozen["fields"].items() for k in keys}}
        def read(arm):
            f=parent/(arm+".json")
            rec=study.load(f) if f.exists() else {}
            return json.loads(rec["raw"]) if rec.get("raw") else None, rec.get("receipt",{})
        split={}
        for t,keys in frozen["fields"].items():
            obj,_=read("reader-"+t)
            if isinstance(obj,dict) and isinstance(obj.get("fields"),dict) and set(obj["fields"])==set(keys):
                split.update(obj["fields"])
        objects=dict(fixed=fixed,direct=read("direct")[0],self=read("self")[0],split={"fields":split})
        frozen_score=study.load(parent/"scores.json")
        by[name]={}
        for mode,obj in objects.items():
            scores=study.score(obj,truth)
            assert scores==frozen_score[mode]
            vals=obj.get("fields",{}) if isinstance(obj,dict) else {}
            sufficient={}
            for k,t in truth.items():
                got=vals.get(k,{})
                req=set(t["refs"])
                suffix=k in ("firefox","edge")
                table=data["compatibility" if suffix else "functional"]
                known={f"{chr(65+i)}{n}" for n,row in table.items() for i,x in enumerate(row) if x}
                refs=got.get("refs",[])
                sufficient[k] = scores[k]["value"] and (not refs if not req else req<=set(refs)<=known)
            by[name][mode]=dict(value=sum(v["value"] for v in scores.values()),strict=sum(v["strict"] for v in scores.values()),
                contains_witnesses=sum(sufficient.values()),false_value_when_missing=sum(v["false_value_when_missing"] for v in scores.values()))
    return by


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    print(json.dumps(audit(p.parse_args().path),indent=2))
