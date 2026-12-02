"""Read prospective choices; replay alternatives on the identical frozen cases and drafts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .demo2_long_document import save
from .demo2_mixed_transfer import key, load_cases, route, score


def read(p):
    return json.loads(p.read_bytes())


def build(fin,papers,receipt):
    frozen=read(receipt/"freeze.json")
    cases=load_cases(fin,papers)
    if any(sha256(p.read_bytes()).hexdigest()!=frozen["hashes"][p.name] for p in [fin,papers,Path(__file__).with_name("demo2_mixed_transfer.py")]):
        raise ValueError("freeze inputs changed")
    rows=[]; totals=Counter()
    for i,(c,entry) in enumerate(zip(cases,frozen["cases"],strict=True)):
        saved=read(receipt/f"{i:02}-choice.json")
        if entry["source_hash"]!=key(json.dumps(c["src"])) or saved["id"]!=entry["id"] or entry["id"]!=c["id"]:
            raise ValueError("case mismatch")
        choice,reason=route(c["kind"],c["q"],c["src"],saved["draft"])
        if (choice,reason)!=(saved["choice"],saved["reason"]):
            raise ValueError("pre-comparison policy changed")
        outcomes={"direct":saved["draft"]}
        calls={"direct":[saved["receipt"]]}
        for arm in ("main","delegate"):
            r=read(receipt/f"{i:02}-{arm}.json")
            outcomes[arm]=r["final"];calls[arm]=calls["direct"]+r["calls"]
        actual=calls["main"]+calls["delegate"][1:]
        totals.update(dict(actual_calls=len(actual),with_usage=sum(x.get("tokens") is not None for x in actual),
                           actual_tokens=sum(x.get("tokens",0) for x in actual)))
        policies={"direct":"direct","main":"main","delegate":"delegate","adaptive":choice,
                  "early_stop_no_delegate":"main" if choice=="delegate" else choice}
        grades={name:{**score(c,outcomes[arm]),"calls":len(calls[arm]),
                      "tokens":sum(rc.get("tokens",0) for rc in calls[arm])} for name,arm in policies.items()}
        rows.append(dict(id=c["id"],group=c["group"],stratum=c["stratum"],choice=choice,reason=reason,grades=grades))
    summary={name:dict(Counter({k:sum(r["grades"][name][k] for r in rows) for k in rows[0]["grades"][name]}))
             for name in rows[0]["grades"]}
    paired={}
    for name in summary:
        delta=[int(r["grades"]["adaptive"]["delivery"])-int(r["grades"][name]["delivery"]) for r in rows]
        paired[name]=dict(rescued=delta.count(1),spoiled=delta.count(-1),tied=delta.count(0))
    return dict(model=frozen["model"],rows=rows,policies=summary,paired=paired,choice_counts=dict(Counter(r["choice"] for r in rows)),**totals)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("finqa","qasper","folder","new_json","new_zip"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    report=build(a.finqa,a.qasper,a.folder)
    save(a.new_json,report)
    with ZipFile(a.new_zip,"x",ZIP_DEFLATED) as z:
        for f in sorted(a.folder.glob("*.json")):
            z.write(f,f.name)
