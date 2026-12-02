"""Reconcile fixed-panel scores and local action receipts without calling an LLM or grader."""
from collections import Counter
from pathlib import Path
from statistics import mean

from officeval_fix20_local_run import OUT, READ, SHA, DUMP, prev, methods, adapter, origin


def summarize():
    manifest=READ(OUT/"freeze.json"); finished=READ(OUT/"generation-complete.json")
    if methods()!=manifest["methods"] or SHA(OUT/"freeze.json")!=finished["freeze_sha256"]:
        raise ValueError("method or receipt drift")
    table=READ(OUT/"formal/score-table.json")["rows"]
    common=[r for r in table if all(r[k] is not None for k in ("B","F","A","R","L"))]
    if [r["task"] for r in table]!=manifest["tasks"] or not common:
        raise ValueError("unexpected scoring panel")
    outcomes={}; counts={a:Counter() for a in ("A","F","L")}; tokens=Counter()
    for row in table:
        t=row["task"]; c=manifest["cases"][t]; p=READ(prev.OUT/"packets"/(t+".json"))
        if row["R"]!=(row["F"] if c["eligible"] else row["B"]):
            raise ValueError("R fallback mismatch")
        row["H"]=row["L"] if p["starting_C_files"] else row["F"]
        copy=row["B"]
        if not p["starting_C_files"]:
            copy=READ(OUT.parent/"officeval-fix20-02-20261125/copy-control"/t/"grade.json")["normalized"]
            copy=None if copy is None else 100*copy
        row["Copy"]=copy
        outcome={"eligible":c["eligible"],"checks":dict(Counter(r["state"] for r in c["rows"])),
                 "H":row["H"],"Copy":copy}
        for a in counts:
            base=OUT/a/"tasks"/t; rp=base/"result.json"; r=READ(rp); att=READ(base/"attempt.json")
            if SHA(rp)!=finished["results"][a][t] or prev.digest_files(base/"delivery")!=r["files"]:
                raise ValueError("published bytes or generation receipt changed")
            if not r["files"] and row[a]!=row["B"]:
                raise ValueError("no-candidate score is not frozen B")
            counts[a]["calls"]+=att["request_attempts"]
            counts[a]["http200"]+=att["http_status"]==200
            counts[a][r["status"]]+=1
            u=att.get("usage")
            if u:
                for key in ("prompt_cache_hit_tokens","prompt_cache_miss_tokens","completion_tokens"):
                    tokens[key]+=u[key]
                counts[a]["known_usage"]+=1
            if a!="F" and r["files"]:
                for unit in p["units"]:
                    picked=[x["id"] for x in c["rows"] if x["key"] in r["selected"] and x["target"]==unit["name"]]
                    src=origin(t,unit); dst=base/"delivery"/unit["name"]
                    if picked:
                        mod,args=adapter(t,p["instruction"],src)
                        if not mod.verify(*args,src,dst,picked):
                            raise ValueError("independent replay did not verify local write: "+t)
                    elif not src or SHA(src)!=SHA(dst):
                        raise ValueError("unselected target changed")
            outcome[a]={"status":r["status"],"failure":r["failure_category"],"selected":r["selected"]}
        outcomes[t]=outcome
    stats={}
    for a,b in (("F","B"),("R","F"),("L","R"),("L","A"),("L","B"),("L","F"),("A","B"),("H","B"),("H","Copy")):
        ds={r["task"]:r[a]-r[b] for r in common if r[a] is not None and r[b] is not None}
        stats[a+"-"+b]={"mean":mean(ds.values()),"win":sum(v>1e-8 for v in ds.values()),
                         "loss":sum(v< -1e-8 for v in ds.values()),
                         "changes":{t:v for t,v in ds.items() if abs(v)>1e-8},
                         "leave_one_out":[f([(sum(ds.values())-v)/(len(ds)-1) for v in ds.values()]) for f in (min,max)]}
    DUMP(OUT/"formal/readback.json",{"tasks":outcomes,"common":len(common),"arms":counts,"tokens":tokens,
         "mean":{k:mean(r[k] for r in common if r[k] is not None) for k in ("B","F","R","A","L","H","Copy")},"effects":stats,
         "score_table_sha256":SHA(OUT/"formal/score-table.json")})


if __name__=="__main__":
    summarize()
