"""Contrast two feasible timelines, never join duration evidence across trials."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    trial: str
    start: str
    end: str
    lo_ms: int
    hi_ms: int | None

    def __post_init__(self):
        if not self.trial or not self.start or not self.end or type(self.lo_ms) is not int or self.lo_ms < 0:
            raise ValueError("expected identified events and nonnegative integer milliseconds")
        if self.hi_ms is not None and (type(self.hi_ms) is not int or self.hi_ms < self.lo_ms):
            raise ValueError("invalid upper bound")


def feasible(spans):
    # Difference constraints t[v] <= t[u] + w, with an implicit zero-valued super-source.
    edges = []
    for s in spans:
        u, v = (s.trial, s.start), (s.trial, s.end)
        edges.append((v, u, -s.lo_ms))
        if s.hi_ms is not None:
            edges.append((u, v, s.hi_ms))
    times = dict.fromkeys({node for u, v, _ in edges for node in (u, v)}, 0)
    for _ in range(len(times)):
        changed = False
        for u, v, weight in edges:
            if times[v] > times[u] + weight:
                times[v] = times[u] + weight
                changed = True
        if not changed:
            break
    else:
        if times:
            return None
    by_trial = {}
    for (trial,event), time in sorted(times.items()):
        by_trial.setdefault(trial,{})[event] = time
    return {k:{e:t-min(v.values()) for e,t in v.items()} for k,v in by_trial.items()}


def audit(spans, trial, start, end, cap_ms):
    if type(cap_ms) is not int or cap_ms < 0:
        raise ValueError("invalid deadline")
    if feasible(spans) is None:
        return dict(verdict="inconsistent", within=None, over=None)
    yes = feasible([*spans,Span(trial,start,end,0,cap_ms)])
    no = feasible([*spans,Span(trial,start,end,cap_ms+1,None)])
    return dict(verdict="unresolved" if yes is not None and no is not None else
                "supported" if yes is not None else "refuted" if no is not None else "inconsistent",
                within=yes, over=no)
