"""Descriptive quality gate from frozen paired outcomes. Never authorizes runtime workers."""
import argparse
import json
from pathlib import Path

from .demo2_equal_calls import ARMS, CASES, digest, summarize


def diagnose(rows, expected):
    keys={(r["case"],r["variant"],r["arm"]) for r in rows}
    if keys!={(c,v,a) for c,v in expected for a in ("direct",*ARMS)} or len(keys)!=len(rows):
        raise ValueError("Expected one cell per material, variant and route")
    summary=summarize(rows)
    controls=("full_history","serial")
    net={c:summary["isolated_vs"][c]["net"] for c in controls}
    guesses={c:summary["totals"][c]["guesses"] for c in (*controls,"isolated")}
    # This checks only the predeclared necessary conditions, not precision or permission.
    reasons=[]
    for c in controls:
        if net[c]<=0:
            reasons.append("no_strict_delivery_gain_vs_"+c)
        if guesses["isolated"]>guesses[c]:
            reasons.append("more_unsafe_guesses_vs_"+c)
    omitted={}
    for family in sorted({r["case"] for r in rows}):
        subset=summarize([r for r in rows if r["case"]!=family])
        omitted[family]={k:subset["isolated_vs"][k] for k in controls}
    return dict(decision="no_quality_case_here" if reasons else "replicate_candidate_only",
                reasons=reasons, paired_delivery_net_counts=net, applicable_guesses=guesses,
                leave_one_material_out=omitted, production_change=False)


def read_receipts(root):
    spec=json.loads(CASES.read_bytes())
    freeze=json.loads((root/"freeze.json").read_bytes())
    if freeze["case_digest"]!=digest(spec):
        raise ValueError("Frozen manifest does not match")
    expected=[(c["id"],v) for c in spec["pairs"] for v in range(1,len(c["variants"])+1)]
    rows=[json.loads((root/f"{c}-{v}-{a}.json").read_bytes()) for c,v in expected for a in ("direct",*ARMS)]
    if summarize(rows)!=json.loads((root/"summary.json").read_bytes()):
        raise ValueError("Run summary differs from rows")
    return diagnose(rows,expected)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--save",type=Path,help="New immutable audit file (never overwrites)")
    args=parser.parse_args()
    result=json.dumps(read_receipts(args.root),ensure_ascii=False,indent=2)
    if args.save:
        with args.save.open("x",encoding="utf-8") as f:
            f.write(result+"\n")
    print(result)
