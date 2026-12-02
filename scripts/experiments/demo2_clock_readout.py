"""Re-grade recorded answers, recompute reference bounds and account for reused memos."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from . import demo2_clock_binding as binding
from . import demo2_clock_review as review
from .demo2_clock_scope import Span, audit
from .replay_demo2_manifest_v2 import ROOT


TRACES = [
    ("demo3-l4-equipment","3a103a9a-dff4-451e-a1d9-134d6bfcedaa"),
    ("demo3-l4-equipment-direct","1d757f5a-f1a2-40dc-94b3-636000d1fe0a"),
    ("demo3-l4-equipment-direct","3b32ae07-169f-4516-8a63-eb6bdd774adc"),
]


def equipment():
    records=[]
    for group, trial in TRACES:
        path=ROOT/"outputs/research"/group/(trial+".json")
        raw=path.read_bytes()
        r=json.loads(raw)
        if not (r["schema"]=="l4-ux-v1" and r["kind"]=="equipment" and r["trial"]==trial):
            raise ValueError("Unexpected evidence owner")
        complete=(r["status"]=="completed" and r["completed"] is True and
                  r["receipt_visible"] is True and r["receipt_verified"] is True)
        if not complete and not (r["status"]=="defer" and r["completed"] is False and not r["receipt_visible"]):
            raise ValueError("Unrecognized terminal event")
        span=Span(trial,"start","visible_receipt" if complete else "deferred",r["duration_ms"],r["duration_ms"])
        records.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha256(raw).hexdigest(),
              kind=r["kind"],observed_end=span.end,observed_ms=span.lo_ms,
              equipment_completion=("supported" if complete and audit([span],trial,"start","visible_receipt",180000)["verdict"]=="supported"
                                    else "not_completed" if not complete else "refuted"),
              human_completion=audit([span],"new_first_user","start","visible_receipt",180000)["verdict"]))
    return records


def readout(folder, second):
    source,drafts=review.inputs()
    get=lambda path:json.loads(path.read_bytes())
    f=get(folder/"freeze.json")
    g=get(second/"freeze.json")
    if (f["sources"]!=source or f["drafts"]!=drafts or f["expected"]!=[review.gold(d) for d in drafts]
        or f["archive_sha256"]!=g["archive_sha256"] or g["archive_sha256"]!=sha256(review.ZIP.read_bytes()).hexdigest()
        or any(sha256(Path(__file__).with_name(k).read_bytes()).hexdigest()!=v for k,v in f["hashes"].items())
        or g["policy_sha256"]!=sha256(Path(binding.__file__).read_bytes()).hexdigest()):
        raise ValueError("Study inputs no longer match freeze")
    totals={}
    spend=Counter()

    def count(calls):
        for x in calls:
            rc=x["receipt"]
            if rc is not None:
                spend.update(requests=1,with_usage=int(rc.get("tokens") is not None),
                             known_tokens=rc.get("tokens") or 0,provider_error=int("error" in rc))

    def record(k,answer,old,d,calls):
        score=review.grade(answer,d)
        if score!=old:
            raise ValueError("Grade changed")
        t=totals.setdefault(k,Counter())
        t.update(whole=int(score["passed"]),invalid=int(not score["valid"]),
                 calls=len([c for c in calls if c["receipt"] is not None]),
                 known_tokens=sum((c["receipt"] or {}).get("tokens") or 0 for c in calls))
        if score["valid"]:
            for i,spans in review.gold(d).items():
                got=score["observed"][i]
                if spans:
                    t.update(exact_removal=int(spans==got), missed=int(not got))
                else:
                    t.update(clean_left=int(not got),unneeded_deletion=int(bool(got)))
    for i,d in enumerate(drafts,1):
        a=get(folder/f"draft-{i}.json")
        b=get(second/f"draft-{i}.json")
        for k,x in a["arms"].items():
            record(k,x["result"],a["grades"][k],d,[x]+([] if k=="direct" else [a["prep"][k.split("_")[0]]]))
        record("manual_binding",review.local_review(d["rows"]),a["grades"]["local"],d,[])
        for k in ("joint","shared","separated"):
            calls=b["calls"]
            if k=="joint":
                p=calls[k]["result"]
                p=p if isinstance(p,dict) and set(p)=={"claims","evidence"} else {}
                e,c,used=p.get("evidence"),p.get("claims"),[calls[k]]
            else:
                used=[calls[k+"_e"],calls[k+"_c"]]
                e,c=[x["result"] for x in used]
            edit=binding.combine(e,c,d["rows"],source)
            if edit!=b["edits"][k]:
                raise ValueError("Binding changed")
            record(k,edit,b["grades"][k],d,used)
        count([*a["arms"].values(),*a["prep"].values(),*b["calls"].values()])
    return dict(tasks=1,unique_timing_drafts=3,unique_field_note_pairs=len({(r["field"],r["note"]) for d in drafts for r in d["rows"].values()}),
                bad_deadline_rows=1,returned_counting_scope="three deduplicated drafts of four rows each",
                routes=totals,actual=spend,clock_proof=review.clock_proof(),independent_equipment=equipment())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for field in ("first","second","new_output"):
        p.add_argument(field,type=Path)
    a=p.parse_args()
    out=readout(a.first,a.second)
    review.write(a.new_output,out)
    print(json.dumps(out,indent=2))
