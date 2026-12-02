"""Offline, finite evidence-query planner. It never invokes a model or approves an action."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations


@dataclass(frozen=True)
class Question:
    key: str
    units: int = 1  # Reserved units for this query, not measured model cost.
    available: bool = True  # Can obtain a verified answer from the approved scope.


@dataclass(frozen=True)
class World:
    decision: str
    answers: tuple[str, ...]  # Same order as the question definitions.


@dataclass(frozen=True)
class Policy:
    worst_units: int
    question: str | None = None
    decision: str | None = None
    branches: tuple[tuple[str, "Policy"], ...] = ()


@dataclass(frozen=True)
class Plan:
    status: str
    possible: tuple[str, ...]
    adaptive: Policy | None = None
    static_questions: tuple[str, ...] | None = None
    static_units: int | None = None


def compile_queries(
    questions: tuple[Question, ...],
    worlds: tuple[World, ...],
    *,
    observed: Mapping[str, str],
    budget: int,
    allowed: bool,
) -> Plan:
    """Plan for all supplied worlds; observed values must come from a trusted validator.

    A missing or unverified reply is not an observation. Contradiction forces review.
    This only proposes queries; the caller must independently authorize taking them.
    """
    if not allowed:
        return Plan("blocked", ())
    keys = tuple(q.key for q in questions)
    if (
        type(budget) is not int
        or budget < 0
        or len(questions) > 12
        or not 1 <= len(worlds) <= 64
        or len(set(keys)) != len(keys)
        or any(not q.key or type(q.units) is not int or q.units <= 0 for q in questions)
        or any(not w.decision or len(w.answers) != len(keys) or not all(w.answers) for w in worlds)
        or not observed.keys() <= set(keys)
    ):
        raise ValueError("invalid or unbounded query contract")
    observations = tuple((keys.index(k), v) for k, v in observed.items())
    worlds = tuple(w for w in worlds if all(w.answers[i] == v for i, v in observations))
    if not worlds:
        return Plan("contradiction", ())
    possible = tuple(sorted({w.decision for w in worlds}))
    if len(possible) == 1:
        return Plan("stable", possible, Policy(0, decision=possible[0]), (), 0)

    usable = tuple(sorted(
        (i for i, q in enumerate(questions) if q.available and q.key not in observed),
        key=lambda i: keys[i],
    ))

    # Distinct decisions sharing the full available signature cannot be separated.
    def separates(indices):
        seen = {}
        for world in worlds:
            signature = tuple(world.answers[i] for i in indices)
            if seen.setdefault(signature, world.decision) != world.decision:
                return False
        return True

    if not separates(usable):
        return Plan("unresolvable", possible)

    static_units, static_keys = min(
        (sum(questions[i].units for i in subset), tuple(keys[i] for i in subset))
        for size in range(1, len(usable) + 1)
        for subset in combinations(usable, size)
        if separates(subset)
    )

    @lru_cache(None)
    def optimal(remaining):
        labels = {worlds[w].decision for w in remaining}
        if len(labels) == 1:
            return Policy(0, decision=next(iter(labels)))
        candidates = []
        for i in usable:
            groups = defaultdict(list)
            for w in remaining:
                groups[worlds[w].answers[i]].append(w)
            if len(groups) < 2:  # An already answered or redundant question cannot split this state.
                continue
            branches = tuple((a, optimal(tuple(group))) for a, group in sorted(groups.items()))
            cost = questions[i].units + max(p.worst_units for _, p in branches)
            candidates.append(Policy(cost, question=keys[i], branches=branches))
        return min(candidates, key=lambda p: (p.worst_units, p.question))

    adaptive = optimal(tuple(range(len(worlds))))
    if adaptive.worst_units > budget:
        return Plan("over_budget", possible, static_units=static_units)
    return Plan("candidate", possible, adaptive, static_keys if static_units <= budget else None, static_units)
