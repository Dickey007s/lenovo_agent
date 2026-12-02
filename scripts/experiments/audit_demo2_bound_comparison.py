"""Rebuild scores and cost from sealed per-call responses without another model call."""
import argparse
import json
from pathlib import Path
from . import demo2_bound_comparison as b
from . import demo2_bound_revision as rev


def load(p):
    return json.loads(p.read_bytes())


def audit(src, paired, changed):
    ds = {}
    for name, profile in {**b.SOURCES, "E2":rev.REV}.items():
        p = src/(name+".md")
        assert b.sha(p) == profile[-1]
        ds[name] = {f"{name[0]}{n}":s for n,s in enumerate(p.read_text(encoding="utf8").splitlines(),1) if s.strip()}
    for path, module, key in [(paired,b,"code_sha"),(changed,rev,"code_sha"),(changed,b,"base_sha")]:
        assert load(path/"freeze.json")[key] == b.sha(Path(module.__file__))
    costs = {}
    def read(path, ids, mask):
        rec = load(path)
        costs[str(path)] = rec["receipt"]["tokens"]
        assert type(costs[str(path)]) is int and costs[str(path)] > 0
        scope = {n[0]:{k:v for k,v in ds[n].items() if k not in mask} for n in ids}
        return b.matrix(json.loads(rec["raw"]),scope)
    rows = []
    for name,mask in b.MASK.items():
        path = paired/name
        direct = read(path/"direct.json",["M","E"],mask)
        after = read(path/"self.json",["M","E"],mask)
        delegated = {k:v for d in ("M","E") for k,v in read(path/f"reader-{d}.json",[d],mask).items()}
        scores = {k:b.score(c,mask) for k,c in [("direct",direct),("self",after),("isolated",delegated)]}
        assert scores == load(path/"scores.json")
        rows.append([name, [sum(x.values()) for x in scores.values()],
                     [costs[str(path/"direct.json")], costs[str(path/"direct.json")]+costs[str(path/"self.json")],
                      sum(costs[str(path/f"reader-{d}.json")] for d in ("M","E"))]])
    local = {n:read(changed/f"local-{n}.json",[n],set()) for n in ds}
    new = {k:read(changed/(k+"-new.json"),["M","E2"],set()) for k in ("joint","self")}
    stale = {**local["M"],**local["E"]}
    scores = dict(before=b.score(stale,set()),stale=rev.grade(stale),
                  refreshed=rev.grade({**local["M"],**local["E2"]}),direct_new=rev.grade(new["joint"]),
                  self_new=rev.grade(new["self"]))
    result = load(changed/"results.json")
    assert scores == result["grades"]
    first,other,reused,replaced=result["cache"]
    assert first.replace("miss:","hit:") == reused and other != replaced and replaced.startswith("miss:")
    return dict(original=rows,substitution_errors={k:[t for t,ok in s.items() if not ok] for k,s in scores.items()},
                total_calls=len(costs),total_tokens=sum(costs.values()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("src","paired","changed"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    print(json.dumps(audit(a.src,a.paired,a.changed),indent=2))
