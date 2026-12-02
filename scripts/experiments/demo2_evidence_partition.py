"""Generate a candidate pair of read-only assignments, never a dispatch permit."""
from itertools import combinations


def propose(fields, source_sizes, *, together=(), context_cap):
    """Each confirmed field declares all required source IDs. Sizes/cap use the same unit.

    Each side must have private material. Truly independent re-review of the *same*
    evidence is a distinct candidate and should not be conflated with partitioning.
    """
    if type(context_cap) is not int or context_cap < 1:
        raise ValueError("expected a positive source-context cap")
    if any(type(size) is not int or size <= 0 for size in source_sizes.values()):
        raise ValueError("expected positive source sizes")
    needs = {k: frozenset(v) for k, v in fields.items()}
    groups = [frozenset(g) for g in together]
    if any(not g or not g <= needs.keys() for g in groups):
        raise ValueError("unknown or empty joint-read group")
    if any(not refs or not refs <= source_sizes.keys() for refs in needs.values()):
        return {"status": "missing_source"}
    names = sorted(needs)
    if not 2 <= len(names) <= 12:
        return {"status": "outside_search_scope"}
    size = lambda refs: sum(source_sizes[r] for r in refs)
    best = None
    # Fix the first field on the left to avoid mirror partitions.
    for k in range(len(names)-1):
        for extra in combinations(names[1:], k):
            left = {names[0], *extra}
            if any(g & left and g - left for g in groups):
                continue
            right = set(names) - left
            a, b = (frozenset.union(*(needs[f] for f in side)) for side in (left, right))
            if not a-b or not b-a or max(size(a), size(b)) > context_cap:
                continue
            key = (size(a & b), max(size(a), size(b)), tuple(sorted(left)))
            if best is None or key < best[0]:
                best = (key, [dict(fields=sorted(side), sources=sorted(sources))
                              for side, sources in ((left, a), (right, b))])
    if best is None:
        return {"status": "no_feasible_split"}
    key, jobs = best
    return dict(status="candidate_only", jobs=jobs, duplicate_context=key[0],
                peak_context=key[1], merge_sources=sorted(set.union(*(set(j["sources"]) for j in jobs))))
