"""Build the three-stage readout and independent example distributions for published margins."""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .demo2_amendment_pairs import write
from .demo2_public_desk_handoff import DATES, ARMS, score


def witness(groups, n, target, concentrate):
    # Construct (not infer) allocations: give spare accounts to the target last/first.
    parties = {k:1 for k,v in groups.items() if v>0}
    spare = n-sum(parties.values())
    # In a concentrated witness, other types consume spare seats first.
    order = sorted(parties, key=lambda k: k==target if concentrate else k!=target)
    for k in order:
        add = min(groups[k]-1,spare)
        parties[k] += add
        spare -= add
    if spare or n<sum(1 for v in groups.values() if v):
        raise ValueError("infeasible")
    allocation = {}
    for k,num in parties.items():
        base,rem = divmod(groups[k],num)
        allocation[k] = ([groups[k]-num+1]+[1]*(num-1) if k==target and concentrate else
                         [base+1]*rem+[base]*(num-rem))
    if sum(map(len,allocation.values()))!=n or not all(sum(allocation.get(k,[]))==v for k,v in groups.items()):
        raise AssertionError("witness does not reproduce the released data")
    return allocation


def build(primary, control, comp):
    def read(path):
        return json.loads(path.read_bytes())
    cases = read(primary/"freeze.json")["cases"]
    gold2 = read(control/"freeze.json")["truth"]
    p_scores,s_scores,primary_calls,unique_calls = {},{},{},[]
    witnesses = {}
    for d in DATES:
        c=cases[d]
        op, = [o for o in c["materials"]["tape"] if o["operationType"]=="Reverse Repo"
               and o["operationDate"]==c["gold"]["effective"] and o["term"]=="Overnight"]
        groups = {row["counterpartyType"]:row["amtAccepted"] for row in op["propositions"]}
        witnesses[d]={}
        for k in gold2[d]:
            extremes = [witness(groups,op["acceptedCpty"],k,mode) for mode in (False,True)]
            attained = [max(v[k]) for v in extremes]
            if attained != [gold2[d][k]["lo"],gold2[d][k]["hi"]]:
                raise AssertionError("sharp endpoints not attained")
            witnesses[d][k]=dict(group_total=groups[k],attained=attained)
        for arm in ARMS:
            main=read(primary/f"{d}-{arm}.json")
            p_scores.setdefault(arm,[]).append(score(main["out"],c["gold"]))
            primary_calls.setdefault(arm,[]).extend(main["calls"])
            unique_calls.extend(main["calls"])
            if arm=="cards":
                more=read(control/(d+".json"))
                out=more["output"]
                unique_calls.append(more["receipt"])
            else:
                more=read(comp/f"{d}-{arm}.json")
                out=more["out"]
                # main draft = cards result; serial and isolated share exactly one note reader.
                unique_calls.extend(more["calls"][1:] if arm in ("main","serial") else more["calls"])
            for k,truth in gold2[d].items():
                cell=out.get(k,{}) if isinstance(out,dict) else {}
                s_scores.setdefault(arm,[]).append(dict(date=d,type=k,expected=truth["status"],
                    actual=cell.get("value") if isinstance(cell,dict) else None))
    return dict(primary={a:dict(value_complete=sum(all(v["value"] for v in s["fields"].values()) for s in rows),
                     passed=sum(s["passed"] for s in rows),false_clearance=sum(s["false_clearance"] for s in rows),
                     calls=len(primary_calls[a]),tokens=sum(c.get("tokens",0) for c in primary_calls[a]))
                     for a,rows in p_scores.items()}, specificity=s_scores,witnesses=witnesses,
                label_counts=dict(Counter(r["expected"] for r in s_scores["main"])),actual_requests=len(unique_calls),
                responses_with_usage=sum(c.get("tokens") is not None for c in unique_calls),
                known_tokens=sum(c.get("tokens",0) for c in unique_calls))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("primary","controls","comparison","new_json","new_zip"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    report=build(a.primary,a.controls,a.comparison)
    write(a.new_json,report)
    with ZipFile(a.new_zip,"x",ZIP_DEFLATED) as z:
        for label,path in (("primary",a.primary),("control",a.controls),("comparison",a.comparison)):
            for entry in sorted(path.glob("*.json")):
                z.write(entry,label+"/"+entry.name)
