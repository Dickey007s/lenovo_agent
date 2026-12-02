"""Separate visible treatment differences from identical drafts in the issued blind study."""
from itertools import combinations

from .demo2_split_exception import score


def edit_range(public, gold):
    # Enumerate the actual select/checkbox states. Each field is independently editable.
    refs=sorted(public["sources"])
    if len(refs)>8:
        raise ValueError("Unexpected source count in frozen blind form")
    bounds={}
    for field,opts in public["fields"].items():
        old=public["draft"][field]
        changes=set()
        for n in range(len(refs)+1):
            for selection in combinations(refs,n):
                for value in opts:
                    cell={"value":value,"refs":list(selection)}
                    trial={**public["draft"],field:cell}
                    g=score({"items":trial},public["fields"],gold)["fields"][field]
                    if g["value"] and g["refs"]:
                        changes.add(int(value!=old["value"] or set(selection)!=set(old["refs"])))
        if not changes: raise ValueError("No representable passing answer")
        bounds[field]=(min(changes),max(changes))
    return bounds


def differences(a,b):
    # Browser orders sources by ID, fields/options by insertion order, and renders refs as checks.
    if (a["task"]!=b["task"] or a["sources"]!=b["sources"] or
            list(a["fields"].items())!=list(b["fields"].items())):
        raise ValueError("Within-case inputs differ beyond the draft")
    changes={}
    for k in a["fields"]:
        left,right=a["draft"][k],b["draft"][k]
        value=left["value"]!=right["value"]
        refs=set(left["refs"])!=set(right["refs"])
        if value or refs:
            changes[k]="value_and_refs" if value and refs else "value" if value else "refs"
    return changes


def stratify(packets,result):
    index={(c,v,a):(p,g,edit_range(p,g)) for tasks in packets.values() for p,a,c,v,g in tasks}
    cells=sorted({(c,v) for c,v,a in index})
    observed={(r["case"],r["variant"],r["arm"]):r for r in result["records"]}
    comparison={}
    for base in result["isolated_minus_baseline_paired_sums"]:
        pairs=[]
        for c,v in cells:
            x,ig,ib=index[c,v,"isolated"]
            y,bg,bb=index[c,v,base]
            if ig!=bg: raise ValueError("Within-case scoring rules differ")
            diff=differences(x,y)
            lo=sum(ib[k][0]-bb[k][1] for k in x["fields"])
            hi=sum(ib[k][1]-bb[k][0] for k in x["fields"])
            pair=dict(case=c,variant=v,different_fields=diff,material="different" if diff else "identical",
                      passing_delta_range=[lo,hi],initial_deliverable={
                          arm:score({"items":pub["draft"]},pub["fields"],ig)["deliverable"]
                          for arm,pub in (("isolated",x),(base,y))},observed=None)
            ri,rb=observed.get((c,v,"isolated")),observed.get((c,v,base))
            if ri is not None and rb is not None:
                changes=set(ri["changed_final_fields"]),set(rb["changed_final_fields"])
                d=len(changes[0])-len(changes[1])
                direct=len(changes[0]&diff.keys())-len(changes[1]&diff.keys())
                pair["observed"]=dict(changed_fields=d,changed_on_differing_fields=direct,
                    changed_on_shared_fields=d-direct,opens=ri["source_opens"]-rb["source_opens"],
                    both_deliverable=ri["final_pass"] and rb["final_pass"])
                if pair["observed"]["both_deliverable"] and not lo<=d<=hi:
                    raise ValueError("Paired observation outside exact attainable bounds")
            pairs.append(pair)
        strata={}
        for kind in ("identical","different"):
            subset=[p for p in pairs if p["material"]==kind]
            oo=[p["observed"] for p in subset if p["observed"] is not None]
            strata[kind]=dict(planned=len(subset),returned_pairs=len(oo),
                passing_delta_range=[sum(p["passing_delta_range"][j] for p in subset) for j in (0,1)],
                observed_sums={k:sum(o[k] for o in oo) for k in
                    ("changed_fields","changed_on_differing_fields","changed_on_shared_fields","opens","both_deliverable")} if oo else None)
        check=result["isolated_minus_baseline_paired_sums"][base]
        if sum(s["returned_pairs"] for s in strata.values())!=check["n"] or any(
            sum((s["observed_sums"] or {}).get(k,0) for s in strata.values())!=check[total]
            for k,total in (("changed_fields","fields_changed"),("opens","source_opens"))):
            raise ValueError("Material strata do not recover legacy paired totals")
        comparison[base]=dict(pairs=pairs,strata=strata)
    return comparison
