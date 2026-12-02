"""Post-run scale audit. Keep the preregistered-by-code scores; never match by trying both scales."""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from .demo2_long_document import save
from .demo2_mixed_transfer import load_cases, score


def reference(question,program,raw):
    # The prompt requests fractions. Only convert a percentage question with an explicit
    # terminal percent conversion of a previous intermediate in the annotator's program.
    if re.search(r'\b(percent|percentage)\b',question,re.I) and re.search(
        r'(?:^|,\s*)multiply\(\s*(?:#\d+\s*,\s*const_100|const_100\s*,\s*#\d+)\s*\)\s*$',program):
        return float(Decimal(str(raw))/100)
    return raw


def audit(fin,papers,folder):
    raw={r["id"]:r["qa"] for r in json.loads(fin.read_bytes())}
    cases=load_cases(fin,papers)
    scores={}; corrections=[]; changed_answers=Counter(); changed_refs=Counter()
    for i,c in enumerate(cases):
        if c["kind"]=="numeric":
            qa=raw[c["id"]]
            adj=reference(c["q"],qa["program"],c["gold"])
            if adj!=c["gold"]:
                corrections.append(dict(id=c["id"],original=c["gold"],reference_fraction=adj,program=qa["program"]))
            c={**c,"gold":adj}
        def read(tag):
            return json.loads((folder/f"{i:02}-{tag}.json").read_bytes())
        r=read("choice"); draft=r["draft"]
        proposals={"direct":draft}
        for arm in ("main","delegate"):
            trace=read(arm)
            changed_answers[arm]+=trace["reviewer"]["answer"]!=draft["answer"]
            changed_refs[arm]+=set(trace["reviewer"]["refs"])!=set(draft["refs"])
            proposals[arm]=trace["final"]
        proposals["adaptive"]=proposals[r["choice"]]
        proposals["early_stop_no_delegate"]=proposals["main" if r["choice"]=="delegate" else r["choice"]]
        for k,o in proposals.items():
            scores.setdefault(k,Counter()).update(score(c,o))
    return dict(scope="post-run correction, not the frozen primary score",corrected=corrections,scores=scores,
                reviewers_changing_value=changed_answers,reviewers_changing_reference_set=changed_refs)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("finqa","qasper","folder","new_json"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    save(a.new_json,audit(a.finqa,a.qasper,a.folder))
