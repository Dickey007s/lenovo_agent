"""Separate actionable review flags from successful/corrected answers."""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .demo2_long_document import save


def read(p):
    return json.loads(p.read_bytes())


def build(folder):
    rows=[]; calls=[]
    for i,c in enumerate(read(folder/"freeze.json")["cases"]):
        def arm(name):
            return read(folder/f"{i:02}-{name}.json")
        first,main,blind=map(arm,("choice","main","blind"))
        draft=first["draft"] if isinstance(first["draft"],dict) else {}
        a=draft.get("answer"); definite=a in ("yes","no")
        nominated=first["choice"]=="delegate"
        calls.extend(r["call"] for r in (first,main,blind))
        rows.append(dict(id=c["id"],paper=c["group"],gold=c["gold"],draft=a,nominated=nominated,
                         target=c["gold"]=="unknown" and definite,
                         flags=dict(all_nominated=nominated and definite,
                         empty_citation=nominated and definite and draft.get("refs")==[],
                         main_disputed=nominated and main["signals"]["disputed"],
                         blind_disputed=nominated and blind["signals"]["disputed"],
                         blind_value_change=nominated and blind["signals"]["value_disagreement"],
                         blind_disputed_all=blind["signals"]["disputed"]),
                         invalid_pair=main["signals"]["invalid"] or blind["signals"]["invalid"]))
    scores={}
    for name in rows[0]["flags"]:
        flags=[r for r in rows if r["flags"][name]]
        scores[name]=dict(flags=len(flags),captured=sum(r["target"] for r in flags),
                          on_answerable=sum(r["gold"]!="unknown" for r in flags),
                          missed=sum(r["target"] and not r["flags"][name] for r in rows))
    return dict(rows=rows,scores=scores,nominated=sum(r["nominated"] for r in rows),
                targets=sum(r["target"] for r in rows),unnecessary_abstentions=sum(r["gold"]!="unknown" and
                r["draft"]=="unknown" for r in rows),classes=dict(Counter(r["gold"] for r in rows)),
                calls=len(calls),with_usage=sum(x.get("tokens") is not None for x in calls),
                known_tokens=sum(x.get("tokens",0) for x in calls))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("folder","new_json","new_zip"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    save(a.new_json,build(a.folder))
    with ZipFile(a.new_zip,"x",ZIP_DEFLATED) as z:
        for f in sorted(a.folder.glob("*.json")):
            z.write(f,f.name)
