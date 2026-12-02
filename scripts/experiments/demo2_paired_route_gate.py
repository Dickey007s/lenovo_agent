"""Offline, anytime-valid quality gate; replay is descriptive, not prospective validation."""
import argparse
import json
import re
from collections import Counter
from math import exp, log, log1p
from pathlib import Path
from zipfile import ZipFile


STAKES = (0.125, 0.25, 0.5, 0.75)
CONTRASTS = {
    "reader_full": ("fresh_full", "keep_full"),
    "reader_local": ("fresh_local", "keep_local"),
    "material_fresh": ("fresh_full", "fresh_local"),
    "material_keep": ("keep_full", "keep_local"),
}


def log_e(wins, harms, ties, margin):
    if any(type(n) is not int or n < 0 for n in (wins, harms, ties)) or not -1 < margin <= 1:
        raise ValueError("expected nonnegative counts and margin in (-1,1]")
    wealth = [sum(n * log1p(t * (z-margin)/(1+margin))
                  for n, z in ((wins, 1), (harms, -1), (ties, 0))) for t in STAKES]
    pivot = max(wealth)
    return pivot + log(sum(exp(v-pivot) for v in wealth)/len(wealth))


def lower(counts, comparisons, alpha=0.05):
    if type(comparisons) is not int or comparisons < 1 or not 0 < alpha < 1:
        raise ValueError("invalid comparison family")
    if not sum(counts):
        log_e(*counts, 0)  # Validate even on the no-data path.
        return -1.
    target = log(comparisons/alpha)
    lo, hi = -1., 1.
    for _ in range(48):
        mid = (lo+hi)/2
        if log_e(*counts, mid) >= target:
            lo = mid
        else:
            hi = mid
    return lo


def replay(archive):
    seen, rows, skipped = set(), [], []
    with ZipFile(archive) as z:
        (freeze,) = [p for p in z.namelist() if re.fullmatch(r"demo2-meetingbank-\d+T\d+Z/freeze\.json", p)]
        for c in json.loads(z.read(freeze))["cases"]:
            org, date, _ = c["doc"].split("_", 2)
            meeting = org + "_" + date
            if meeting in seen:
                raise ValueError("second agenda item from same dated council meeting")
            seen.add(meeting)
            receipt = json.loads(z.read(freeze.replace("freeze.json", c["key"]+".json")))
            if receipt["key"] != c["key"] or not c["gold"]:
                raise ValueError("invalid archive pairing")
            ans = receipt["answers"]
            if ans["initial"] is None:
                skipped.append(meeting)
                continue
            outcomes = {k: ans[k] == c["gold"] for k in {r for pair in CONTRASTS.values() for r in pair}}
            rows.append({"meeting": meeting, "org": org, "outcomes": outcomes})
    result = {}
    for name, (arm, base) in CONTRASTS.items():
        scores = [int(r["outcomes"][arm])-int(r["outcomes"][base]) for r in rows]
        counts = [scores.count(k) for k in (1, -1, 0)]
        orgs = sorted({r["org"] for r in rows})
        result[name] = dict(counts=counts, lower=lower(counts, len(CONTRASTS)),
                            mean=sum(scores)/len(scores),
                            by_org={o: [s for r,s in zip(rows,scores) if r["org"]==o] for o in orgs})
    return dict(excluded_initial_failure=skipped, paired=len(rows), councils=dict(Counter(r["org"] for r in rows)),
                rows=rows, contrasts=result, family=len(CONTRASTS), alpha=0.05,
                scope="retrospective conditional comparison; not an admission receipt")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    report = json.dumps(replay(args.archive), indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as f:
            f.write(report)
    else:
        print(report)
