"""Fail-closed replay of already-returned aliases, never use official scores to choose."""
from collections import defaultdict
from officeval_fix20_local_run import OUT,READ,DUMP,SHA


def resolve(rows,selections):
    if not isinstance(selections,list) or not selections or not all(isinstance(x,str) for x in selections):
        return None
    refs=defaultdict(set)
    for row in rows:
        for alias in (row["key"],row["id"]):
            refs[alias].add(row["key"])
    allowed={r["key"] for r in rows if r["eligible"] and r["state"]=="missing"}
    if any(len(refs[x])!=1 for x in selections):
        return None
    keys=[next(iter(refs[x])) for x in selections]
    return keys if len(keys)==len(set(keys)) and set(keys)<=allowed else None


def run():
    freeze=READ(OUT/"freeze.json"); marker=READ(OUT/"generation-complete.json"); rows={}
    for t,case in freeze["cases"].items():
        ld=OUT/"L"/"tasks"/t
        lp=ld/"result.json"; att=ld/"attempt.json"
        ap=OUT/"A"/"tasks"/t/"result.json"
        if SHA(lp)!=marker["results"]["L"][t] or SHA(ap)!=marker["results"]["A"][t]:
            raise ValueError("published decision changed")
        l,a=READ(lp),READ(ap); attempt=READ(att)
        if l["selected"]!=attempt["selected"]:
            raise ValueError("selection receipt mismatch")
        record={"route":"L","attempt_sha256":SHA(att),"strict_reason":l["failure_category"]}
        if l["failure_category"]=="unowned_id":
            ids=resolve(case["rows"],l["selected"])
            if ids and set(ids)==set(a["selected"]):
                record.update(route="A",decoded=ids,source_ids=l["selected"],result_sha256=SHA(ap))
        rows[t]=record
    DUMP(OUT/"id-replay-decisions.json",{"rows":rows,"method":SHA(__file__),"selection_freeze":SHA(OUT/"freeze.json")})


if __name__=="__main__":
    run()
