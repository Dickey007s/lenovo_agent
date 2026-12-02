"""Score a reviewer-defined minimum-evidence mapping; do not treat corpus omissions as false positives."""
import argparse
import json
from pathlib import Path

from .replay_demo2_manifest_v2 import digest

# Empty witness lists are manual judgments about these input notes, not about the full meeting.
WITNESSES={
    "IS1003b.rdhillon.s.6": ["ID (Colleague Two) : study the components concept."],
    "IS1003b.rdhillon.s.7": ["For UI designer: more specific plan for UI design.","Design new user interface for UID."],
    "ES2005b.JacquelinePalmer.s.10": [],
    "ES2006b.elana.s.11": [],
    "ES2006b.elana.s.12": ["UID: user interface concept."],
    "ES2006b.elana.s.13": ["ME: trend watching."],
    "ES2006b.elana.s.14": ["ID: components concept."],
}


def audit(root):
    read=lambda p:json.loads(p.read_bytes())
    f=read(root/"freeze.json")
    rows=[]
    candidate_file,=root.glob("candidate-*.json")
    candidates={(r["meeting"],r["arm"]):r for r in read(candidate_file)}
    for meeting,pair in f["minutes"].items():
        for arm,text in pair.items():
            raw=read(root/(meeting+"-"+arm+".json"))
            c=candidates[meeting,arm]
            if c["digest"]!=raw["input_digest"] or c["digest"]!=digest(text) or raw["http"]!=200:
                raise ValueError("different or missing input")
            if raw["response"]["method"]!="model" or c["result"]["method"]!="model":
                raise ValueError("incomparable fallback")
            results={}
            for label,res in [("product",raw["response"]),("candidate",c["result"])]:
                quotes=[q for note in res["human_followups"] for q in note["quotes"]]
                if any(text.count(q)!=1 for q in quotes): raise ValueError("unlocated note")
                cells={}
                for ref in f["annotator_actions"][meeting]:
                    w=WITNESSES[ref["id"]]
                    cells[ref["id"]]=dict(available=any(s in text for s in w),
                        preserved=any(s in q for q in quotes for s in w))
                results[label]=dict(cells=cells,human_notes=len(res["human_followups"]),todo_count=len(res["todos"]))
            rows.append(dict(meeting=meeting,arm=arm,input_digest=c["digest"],results=results,
                             candidate_proposed=c["counts"],candidate_note_quotes=c["result"]["human_followups"]))
    return dict(archive_sha256=f["sha256"],provenance=f["provenance"],selection=f["selection"],rows=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("development",type=Path)
    p.add_argument("holdout",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    report=dict(development=audit(a.development),holdout=audit(a.holdout),witnesses=WITNESSES)
    with a.out.open("x",encoding="utf8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    for stage in ["development","holdout"]:
        for r in report[stage]["rows"]:
            print(stage,r["meeting"],r["arm"],[(k,sum(x["available"] for x in v["cells"].values()),
                  sum(x["preserved"] for x in v["cells"].values())) for k,v in r["results"].items()])
