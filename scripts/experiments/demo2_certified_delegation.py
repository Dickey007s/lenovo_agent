"""Bounded offline policy search over joint, verifier-adopted evidence receipts."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace
from fractions import Fraction
from functools import lru_cache

Receipt = tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class EvidenceWorld:
    decision: str
    values: Receipt


@dataclass(frozen=True)
class Action:
    key: str
    reads: frozenset[str]
    units: int
    delegated: bool = False
    allowed: bool = True


@dataclass(frozen=True)
class Sample:
    # One joint draw across actions, not independent draws per reader.
    world: int
    replies: tuple[Receipt, ...]


@dataclass(frozen=True)
class Policy:
    certification: Fraction = Fraction(0)
    expected_units: Fraction = Fraction(0)
    delegated_calls: Fraction = Fraction(0)
    action: str | None = None
    decision: str | None = None
    branches: tuple[tuple[Receipt, "Policy"], ...] = ()


def _receipt(mapping: Mapping[str, str]) -> Receipt:
    return tuple(sorted(mapping.items()))


def solve(
    worlds: tuple[EvidenceWorld, ...],
    actions: tuple[Action, ...],
    samples: tuple[Sample, ...],
    *,
    observed: Mapping[str, str],
    budget: int,
    authorized: bool,
) -> Policy:
    """Choose actions on observable receipts only; missing receipts never certify facts.

    Each action may be tried once. Costs are fixed reservation units, not elapsed
    seconds. This assumes stable replies regardless of action order: an action that
    sees a prior reply needs its own policy experiment, not reuse of these samples.
    """
    if not authorized:
        return Policy()

    def valid_receipt(receipt):
        return (
            all(isinstance(key, str) and key and isinstance(value, str) and value
                for key, value in receipt)
            and len(dict(receipt)) == len(receipt)
            and receipt == tuple(sorted(receipt))
        )

    if (
        type(budget) is not int or budget < 0
        or not 1 <= len(worlds) <= 64 or len(actions) > 8 or len(samples) > 256
        or len({a.key for a in actions}) != len(actions)
        or any(not w.decision or not valid_receipt(w.values) for w in worlds)
        or not valid_receipt(_receipt(observed))
    ):
        raise ValueError("invalid or unbounded delegation contract")
    slots = set(dict(worlds[0].values))
    if (
        any(dict(w.values).keys() != slots for w in worlds)
        or not observed.keys() <= slots
        or any(not a.key or not a.reads or not a.reads <= slots
               or type(a.units) is not int or a.units < 1 for a in actions)
    ):
        raise ValueError("invalid evidence slots or action cost")
    for sample in samples:
        if (type(sample.world) is not int or not 0 <= sample.world < len(worlds)
                or len(sample.replies) != len(actions)):
            raise ValueError("invalid joint sample")
        truth = set(worlds[sample.world].values)
        for action, reply in zip(actions, sample.replies, strict=True):
            if (not valid_receipt(reply) or not dict(reply).keys() <= action.reads
                    or not set(reply) <= truth):
                raise ValueError("sample receipt is not certified for action and world")

    def possible(evidence):
        held = set(evidence)
        return tuple(i for i, w in enumerate(worlds) if held <= set(w.values))

    @lru_cache(None)
    def plan(evidence, weights, available, left):
        feasible = possible(evidence)
        decisions = {worlds[i].decision for i in feasible}
        if len(decisions) == 1:
            return Policy(certification=Fraction(1), decision=next(iter(decisions)))
        if not decisions or not weights:
            return Policy()
        best = Policy()
        best_key = (Fraction(0), Fraction(0), Fraction(0))
        total = sum(count for _, count in weights)
        for i in available:
            action = actions[i]
            if action.units > left or action.reads <= dict(evidence).keys():
                continue
            rest = tuple(j for j in available if j != i)
            buckets = {}
            for index, count in weights:
                reply = samples[index].replies[i]
                buckets.setdefault(reply, []).append((index, count))
            p, cost, delegation = Fraction(0), Fraction(action.units), Fraction(action.delegated)
            branches = []
            for reply, group in sorted(buckets.items()):
                merged = _receipt(dict(evidence) | dict(reply))
                child = plan(merged, tuple(group), rest, left - action.units)
                weight = Fraction(sum(count for _, count in group), total)
                p += weight * child.certification
                cost += weight * child.expected_units
                delegation += weight * child.delegated_calls
                branches.append((reply, child))
            score = (p, -delegation, -cost)
            if score > best_key:
                best = Policy(p, cost, delegation, action.key, branches=tuple(branches))
                best_key = score
        return best

    evidence = _receipt(observed)
    eligible = set(possible(evidence))
    # Collapse repetitions without changing their empirical weights.
    repetitions = Counter(sample for sample in samples if sample.world in eligible)
    indices = {sample: i for i, sample in enumerate(samples)}
    weights = tuple((indices[sample], n) for sample, n in repetitions.items())
    available = tuple(sorted((i for i, a in enumerate(actions) if a.allowed), key=lambda i: actions[i].key))
    return plan(evidence, weights, available, budget)


def terminal_after(policy: Policy, reply: Mapping[str, str]) -> Policy:
    """Unseen reply combination is a fallback, not a guessed branch."""
    return dict(policy.branches).get(_receipt(reply), Policy())


@dataclass(frozen=True)
class Comparison:
    candidate: Policy
    baseline: Policy

    @property
    def estimated_gain(self) -> Fraction:
        return self.candidate.certification - self.baseline.certification


def compare(
    worlds: tuple[EvidenceWorld, ...],
    actions: tuple[Action, ...],
    samples: tuple[Sample, ...],
    *,
    observed: Mapping[str, str],
    budget: int,
    authorized: bool,
) -> Comparison:
    """Estimate headroom on the supplied samples; not a held-out policy estimate."""
    options = {"observed": observed, "budget": budget, "authorized": authorized}
    baseline_actions = tuple(replace(a, allowed=False) if a.delegated else a for a in actions)
    return Comparison(
        solve(worlds, actions, samples, **options),
        solve(worlds, baseline_actions, samples, **options),
    )
