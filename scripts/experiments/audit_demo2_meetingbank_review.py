"""Rebuild source fingerprints, verify input receipts, and score without another model."""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path

from . import demo2_meetingbank_review as core
from .demo2_meetingbank_patch import patch


def evaluate(answers,gold):
    if answers is None: return dict(exact=0,invalid=len(gold),miss=0,false_return=0,more=0,correct=0)
    assert set(answers)==set(gold)
    pairs=[(a,answers[i]) for i,a in gold.items()]
    return dict(exact=int(all(a==b for a,b in pairs)),invalid=0,miss=sum(a=="flag" and b=="pass" for a,b in pairs),
                false_return=sum(a=="pass" and b=="flag" for a,b in pairs),more=sum(b=="more" for _,b in pairs),
                correct=sum(a==b for a,b in pairs))


def contrast(rows,left,right):
    pairs=[(r[left],r[right]) for r in rows]
    return dict(n=len(pairs),rescued=sum(a["exact"]>b["exact"] for a,b in pairs),
                spoiled=sum(a["exact"]<b["exact"] for a,b in pairs),
                delta_miss=sum(a["miss"]-b["miss"] for a,b in pairs),
                delta_false_return=sum(a["false_return"]-b["false_return"] for a,b in pairs),
                delta_more=sum(a["more"]-b["more"] for a,b in pairs))


async def audit(prior,extension):
    def read(p): return json.loads(p.read_bytes())
    f=read(prior/"freeze.json")
    ext=read(extension/"freeze.json")
    hashes,cases=await core.inputs(core.ROOT/"outputs/research/meetingbank-public-sources")
    assert hashes==f["hashes"] and core.digest(f)==ext["parent"]
    assert core.digest(Path(core.__file__).read_text(encoding="utf8"))==f["script_sha"]
    fs={c["key"]:c for c in f["cases"]}
    totals,common_totals,groups,choices,patches={}, {}, Counter(), Counter(), {}
    n_calls=n_tokens=n_sent=0
    rows,common=[],[]
    for c in cases:
        k=c["key"]
        frozen=fs[k]
        assert frozen["draft_hash"]==core.digest(c["draft"]) and frozen["source_hash"]==core.digest(c["blocks"])
        assert all(c[x]==frozen[x] for x in ("doc","gold","focus","off_window"))
        gold=c["gold"]
        groups.update(gold.values())
        n_sent+=len(gold)
        item=read(prior/(k+".json"))
        a,rc=item["answers"],item["receipts"]
        assert item["choice"]==core.route(a["initial"],c["off_window"])
        choices[item["choice"]]+=1
        base=core.frames(c)
        assert core.digest(base)==rc["initial"]["input_digest"]
        for arm in core.ARMS:
            if arm not in rc:
                assert arm.startswith("keep") and a["initial"] is None and a[arm] is None
            else:
                msg=core.review(base,c,arm,{"labels":a["initial"]})
                assert core.digest(msg)==rc[arm]["input_digest"]
        n_calls+=len(rc)
        n_tokens+=sum(x["tokens"] for x in rc.values())
        preds=dict(a,adaptive=a.get(item["choice"]),accept_all={i:"pass" for i in gold})
        bits={}
        paired=all(a[g] is not None for g in core.ARMS) and a["initial"] is not None
        for name,pred in preds.items():
            score=evaluate(pred,gold)
            path=item["choice"] if name=="adaptive" else name
            used=[] if name=="accept_all" else (["initial"] if (name=="adaptive" or name.startswith("keep")) else [])
            if path in rc and path not in used: used.append(path)
            bits[name]=dict(**score,calls=len(used),tokens=sum(rc[g]["tokens"] for g in used))
            totals.setdefault(name,Counter()).update(bits[name])
            if paired: common_totals.setdefault(name,Counter()).update(bits[name])
        rows.append(bits)
        if paired: common.append(bits)
        if k in ext["targets"]:
            pos=patch(c)
            assert pos==ext["targets"][k]
            p=read(extension/(k+".json"))
            detail={}
            for arm,x in p.items():
                m=base[:]
                if arm=="keep": m.append(dict(role="assistant",content=json.dumps({"labels":a["initial"]})))
                m.append(dict(role="user",content=json.dumps({"additional_blocks":{str(pos):c["blocks"][pos]},"complete":False})+"\nMake a final review of the draft. Use the block IDs for chronological order. "+core.FORMAT))
                assert core.digest(m)==x["receipt"]["input_digest"]
                detail[arm]=dict(score=evaluate(x["answer"],gold),labels=x["answer"],tokens=x["receipt"]["tokens"])
            patches[k]=dict(patch_block=pos,focus=c["focus"],missing=c["off_window"],gold=gold,
                            original=a,patch=detail)
    pairs=[("fresh_full","keep_full"),("fresh_local","keep_local"),("fresh_full","fresh_local"),("keep_full","keep_local"),
           ("adaptive","fresh_full"),("adaptive","initial")]
    return dict(model=f["model"],meetings=len(cases),sentences=n_sent,human_labels=groups,actual_calls=n_calls,actual_tokens=n_tokens,
                routes=choices,totals=totals,common_meetings=len(common),common_totals=common_totals,
                paired={l+"_vs_"+r:contrast(common,l,r) for l,r in pairs},patches=patches,
                patch_calls=sum(len(v["patch"]) for v in patches.values()),patch_tokens=sum(x["tokens"] for v in patches.values() for x in v["patch"].values()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("prior","extension","output"): p.add_argument(name,type=Path)
    args=p.parse_args()
    result=asyncio.run(audit(args.prior,args.extension))
    core.save(args.output,result)
    print(json.dumps(result,ensure_ascii=False,indent=2))
