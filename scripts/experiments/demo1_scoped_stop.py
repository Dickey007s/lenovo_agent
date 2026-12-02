"""Offline stop classifier on typed, authorized record envelopes, not arbitrary document semantics."""

from collections import deque
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Scope:
    object_id: str
    batch: str
    edition: str
    field: str


@dataclass(frozen=True)
class Record:
    record_id: str
    scope: Scope
    value: str
    source: str
    quote: str
    approval: Literal["confirmed", "not_confirmed"] = "confirmed"
    replaces: tuple[str, ...] = ()


@dataclass(frozen=True)
class Witness:
    record: str
    source: str
    line: int
    quote: str
    value: str


@dataclass(frozen=True)
class StopDecision:
    state: Literal["resolved", "business_conflict", "missing_fact", "source_location", "unverified_change"]
    value: str | None = None
    active: tuple[Witness, ...] = ()
    located: tuple[Witness, ...] = ()
    superseded: tuple[str, ...] = ()
    changes: tuple[Witness, ...] = ()
    excluded_scope: tuple[str, ...] = ()
    outstanding: tuple[str, ...] = ()


def _unique_location(text: str, quote: str):
    offset = text.find(quote)
    if offset == -1 or text.find(quote, offset + 1) != -1:
        return None
    return 1 + text.count("\n", 0, offset)


def decide(target: Scope, records: tuple[Record, ...], sources: dict[str, str], *, required_sources: tuple[str, ...]):
    """Carry only applicable and uniquely located evidence into a business decision.

    Scope, value and approval are verified input facts, not derived from quote membership.
    A pending or malformed change cannot cancel an existing claim or create a business choice.
    """
    lookup = {r.record_id: r for r in records}
    scopes = (target, *(r.scope for r in records))
    if (not all(all(isinstance(x, str) and x.strip() for x in (s.object_id, s.batch, s.edition, s.field)) for s in scopes)
        or len(lookup) != len(records)
        or any(not all(x.strip() for x in (r.record_id, r.value, r.source, r.quote)) for r in records)):
        raise ValueError("untyped scope or invalid record")
    relevant = tuple(r for r in records if r.scope == target)
    excluded = tuple(sorted(r.record_id for r in records if r.scope != target))
    absent = tuple(sorted((set(required_sources) | {r.source for r in relevant}) - sources.keys()))
    unmapped = tuple(sorted(set(required_sources) - {r.source for r in records} - set(absent)))
    located = {}
    for r in relevant:
        if r.source not in sources:
            continue
        line = _unique_location(sources[r.source], r.quote)
        if line is not None:
            located[r.record_id] = Witness(r.record_id, r.source, line, r.quote, r.value)
    evidence = {"located": tuple(located[k] for k in sorted(located)), "excluded_scope": excluded}
    if absent:
        return StopDecision("missing_fact", outstanding=absent, **evidence)
    if unmapped:
        return StopDecision("missing_fact", outstanding=unmapped, **evidence)
    unresolved = tuple(sorted({r.record_id for r in relevant} - located.keys()))
    if unresolved:
        return StopDecision("source_location", outstanding=unresolved, **evidence)
    if not relevant:
        return StopDecision("missing_fact", outstanding=(target.field,), **evidence)

    # An edge must refer to a locatable, applicable older record. In the frozen input,
    # explicit edges define authority order; filename, file date and model role do not.
    by_id = {r.record_id: r for r in relevant}
    bad = {r.record_id for r in relevant if r.approval != "confirmed" or len(set(r.replaces)) != len(r.replaces)
           or any(k not in by_id or k == r.record_id for k in r.replaces)}
    if bad:
        return StopDecision("unverified_change", outstanding=tuple(sorted(bad)), **evidence)

    inbound = dict.fromkeys(by_id, 0)
    for r in relevant:
        for old in r.replaces:
            inbound[old] += 1
    ready = deque(k for k, n in inbound.items() if n == 0)
    while ready:
        for old in by_id[ready.popleft()].replaces:
            inbound[old] -= 1
            if inbound[old] == 0:
                ready.append(old)
    affected = tuple(sorted(k for k, n in inbound.items() if n))
    if affected:
        return StopDecision("unverified_change", outstanding=affected, **evidence)

    withdrawn = tuple(sorted({old for r in relevant for old in r.replaces}))
    active = tuple(located[k] for k in sorted(by_id.keys() - set(withdrawn)))
    changes = tuple(located[r.record_id] for r in sorted(relevant, key=lambda r: r.record_id) if r.replaces)
    values = {item.value for item in active}
    return StopDecision(
        "resolved" if len(values) == 1 else "business_conflict",
        value=next(iter(values)) if len(values) == 1 else None,
        active=active, superseded=withdrawn, changes=changes, **evidence,
    )
