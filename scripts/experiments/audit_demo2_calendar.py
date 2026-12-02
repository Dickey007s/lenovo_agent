"""Post-run sensitivity check; never change frozen rows or their schema gate."""
import argparse
import json
from pathlib import Path

from .demo2_calendar_holdout import ARMS, score


def review(root):
    spec = json.loads((root / "freeze.json").read_bytes())["spec"]
    outcomes = {}
    for arm in ARMS:
        records = []
        for day in spec["cases"]:
            raw = json.loads((root / f"{day}-{arm}.json").read_bytes())
            out = raw["answer"]
            strict = score(spec,day,out)
            if (raw["day"],raw["arm"],raw["score"]) != (day,arm,strict):
                raise ValueError("row identity or frozen scoring differs")
            changed = isinstance(out,dict) and "残奥会延期决议" in out and "延期决议" not in out
            readable = dict(out) if changed else out
            if changed:
                readable["延期决议"] = readable.pop("残奥会延期决议")
            content = score(spec,day,readable)
            # Inspect every returned cell, including keys the strict schema rejected.
            refs = [r for cell in (out.values() if isinstance(out,dict) else []) if isinstance(cell,dict)
                    and isinstance(cell.get("refs"),list) for r in cell["refs"] if isinstance(r,str)]
            records.append(dict(day=day,strict=strict["deliverable"],aliased=changed,
                                content=content["deliverable"],future=sum(r in spec["sources"] and spec["sources"][r]["pub"]>day for r in refs),
                                guesses=sum(c["guess"] for c in content["fields"].values()),false_stops=sum(c["false_stop"] for c in content["fields"].values()),
                                calls=len(raw["receipts"]),tokens=sum(x["tokens"] for x in raw["receipts"])))
        outcomes[arm]=records
    pairs={}
    for control in ("full_history","serial"):
        pairs[control]={}
        for key in ("strict","content"):
            deltas=[int(d[key])-int(c[key]) for d,c in zip(outcomes["isolated"],outcomes[control],strict=True)]
            pairs[control][key]={"rescued":deltas.count(1),"broken":deltas.count(-1),"tied":deltas.count(0)}
    return {"records":outcomes,"isolated_against":pairs,"independent_events":1}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    args=parser.parse_args()
    result=review(args.run)
    with (args.run/"alias-audit.json").open("x",encoding="utf8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
    for arm,rows in result["records"].items():
        print(arm,{k:sum(r[k] for r in rows) for k in ("strict","content","future","guesses","false_stops","calls","tokens")})
