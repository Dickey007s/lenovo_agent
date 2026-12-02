"""Research selector, not production admission. Caps and motif are known at decision time."""
from collections import defaultdict
from dataclasses import dataclass
from math import log, sqrt


def conservative_gain(records, arm, baselines, *, motif, simultaneous_tests, alpha=0.05):
    """Fixed motif and graph family; records are paired calibration runs, clustered by meeting.

    Under independent, exchangeable meeting clusters the Hoeffding/union bound is one-sided
    and simultaneous. Do not claim that guarantee for variants of a single source packet.
    """
    if not baselines or simultaneous_tests < len(baselines) or not 0 < alpha < 1:
        raise ValueError("predeclare all graph/motif/comparator tests")
    clusters = defaultdict(list)
    ids = set()
    for r in records:
        if r["motif"] != motif:
            continue
        key = (r["meeting"], r["pair"])
        if key in ids:
            raise ValueError("duplicate pair")
        ids.add(key)
        scores = r["delivered"]
        if any(type(scores.get(k)) is not bool for k in [arm, *baselines]):
            raise ValueError("missing comparison; explicit failed runs must be scored False")
        clusters[r["meeting"]].append([int(scores[arm])-int(scores[b]) for b in baselines])
    if not clusters:
        return None
    mus = [sum(sum(row[j] for row in grp)/len(grp) for grp in clusters.values())/len(clusters)
           for j in range(len(baselines))]
    radius = sqrt(2*log(simultaneous_tests/alpha)/len(clusters))
    return max(-1.0,min(mus)-radius)


@dataclass(frozen=True)
class Choice:
    graph: str
    extra_token_cap: int
    gain_lower: float
    allowed: bool  # independent permission, source availability, and critical-risk gate


def allocate(tasks, extra_budget):
    """After reserving one feasible baseline per task, maximize conservative extra deliveries."""
    if type(extra_budget) is not int or extra_budget < 0:
        raise ValueError("reserve feasible baseline costs first")
    dp = {0:(0.0,())}
    for proposals in tasks:
        next_dp = {}
        for used,(value,route) in dp.items():
            for c in [Choice("baseline",0,0.0,True),*proposals]:
                if type(c.extra_token_cap) is not int or c.extra_token_cap < 0 or not -1<=c.gain_lower<=1:
                    raise ValueError("invalid action bound")
                if not c.allowed or (c.graph!="baseline" and c.gain_lower<=0):
                    continue
                cost=used+c.extra_token_cap
                candidate=(value+c.gain_lower,route+(c.graph,))
                if cost<=extra_budget and (cost not in next_dp or candidate[0]>next_dp[cost][0]):
                    next_dp[cost]=candidate
        dp=next_dp
    spend=max(dp,key=lambda k:(dp[k][0],-k))
    return dict(graphs=list(dp[spend][1]),reserved_extra=spend,gain_lower_sum=dp[spend][0])
