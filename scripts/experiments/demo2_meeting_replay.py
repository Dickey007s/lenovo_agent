"""Offline evidence-first action ledger. This module never starts tasks."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Literal

Field = Literal["owner", "deadline", "condition", "deliverable"]
Kind = Literal["proposal", "commit", "amend", "withdraw", "complete", "dispute"]
Status = Literal["proposed", "active", "conditional", "withdrawn", "complete", "needs_review"]
FIELDS = ("owner", "deadline", "condition", "deliverable")
KINDS = ("proposal", "commit", "amend", "withdraw", "complete", "dispute")
WORDS = re.compile(r"[a-z0-9]+|[\u3400-\u9fff]+", re.IGNORECASE)
REVISION_SIGNALS = re.compile(
    r"\b(?:instead|cancel(?:led)?|withdrawn|correction|postpone[ds]?|not anymore)\b"
    r"|撤回|取消|更正|改成|改为|不再|暂缓|改期|以.{1,16}为准",
    re.IGNORECASE,
)


@dataclass(frozen=True, order=True)
class Evidence:
    turn: int
    start: int
    end: int


@dataclass(frozen=True)
class Claim:
    field: Field
    value: str | None
    quote: str


@dataclass(frozen=True)
class Event:
    item: str
    kind: Kind
    turn: int
    quote: str
    previous: Evidence | None = None
    patch: tuple[Claim, ...] = ()


@dataclass(frozen=True)
class Fact:
    value: str
    evidence: Evidence


@dataclass(frozen=True)
class Item:
    key: str
    status: Status
    head: Evidence
    facts: dict[Field, Fact]
    history: tuple[Evidence, ...]


@dataclass(frozen=True)
class Replay:
    items: dict[str, Item]
    rejected: tuple[tuple[Event, str], ...]


def locate(text: str, turn: int, quote: str) -> Evidence:
    if not quote.strip():
        raise ValueError("empty_quote")
    start = text.find(quote)
    if start < 0:
        raise ValueError("quote_not_found")
    if text.find(quote, start + 1) >= 0:
        raise ValueError("quote_ambiguous")
    return Evidence(turn, start, start + len(quote))


def read_event(turns: Sequence[str], event: Event) -> tuple[Evidence, dict[Field, Fact | None]]:
    if not event.item.strip() or event.kind not in KINDS or not 0 <= event.turn < len(turns):
        raise ValueError("invalid_event")
    source = turns[event.turn]
    ref = locate(source, event.turn, event.quote)
    patch: dict[Field, Fact | None] = {}
    for claim in event.patch:
        if claim.field not in FIELDS or claim.field in patch:
            raise ValueError("invalid_patch")
        field_ref = locate(source, event.turn, claim.quote)
        if not (ref.start <= field_ref.start < field_ref.end <= ref.end):
            raise ValueError("field_outside_event")
        if claim.value is None:
            if event.kind != "amend" or claim.field == "deliverable":
                raise ValueError("invalid_clear")
            patch[claim.field] = None
            continue
        # Values are source extracts, not a paraphrase of a possibly different fact.
        if not claim.value.strip() or claim.value not in claim.quote:
            raise ValueError("field_value_not_in_quote")
        patch[claim.field] = Fact(claim.value, field_ref)
    if event.kind in ("withdraw", "complete", "dispute") and patch:
        raise ValueError("terminal_event_has_patch")
    if event.kind == "amend" and not patch:
        raise ValueError("empty_amendment")
    return ref, patch


def replay(turns: Sequence[str], events: Sequence[Event]) -> Replay:
    """Adopt anchored transitions only against the specified previous event."""
    valid: list[tuple[Evidence, Event, dict[Field, Fact | None]]] = []
    rejected: list[tuple[Event, str]] = []
    seen: set[Event] = set()
    for event in events:
        if event in seen:
            continue
        seen.add(event)
        try:
            ref, patch = read_event(turns, event)
            valid.append((ref, event, patch))
        except ValueError as error:
            rejected.append((event, str(error)))

    items: dict[str, Item] = {}
    # Group on position without using worker response order to break ties.
    positions: dict[tuple[int, int, str], list[tuple[Evidence, Event, dict[Field, Fact | None]]]] = {}
    for ref, event, patch in valid:
        positions.setdefault((ref.turn, ref.start, event.item), []).append((ref, event, patch))
    for key in sorted(positions):
        candidates = positions[key]
        ref, event, patch = candidates[0]
        old = items.get(event.item)
        if len(candidates) != 1:
            rejected.extend((e, "conflicting_event_candidates") for _, e, _ in candidates)
            if old is not None:
                items[event.item] = replace(old, status="needs_review")
            continue
        if old is None:
            if event.previous is not None or event.kind not in ("proposal", "commit") or "deliverable" not in patch:
                rejected.append((event, "missing_anchored_origin"))
                continue
        elif event.previous != old.head or (ref.turn == old.head.turn and ref.start < old.head.end):
            rejected.append((event, "stale_or_overlapping_transition"))
            if old.status in ("active", "conditional"):
                items[event.item] = replace(old, status="needs_review")
            continue
        elif not (
            (old.status == "proposed" and event.kind in ("commit", "dispute", "withdraw"))
            or (old.status in ("active", "conditional") and event.kind in ("amend", "withdraw", "complete", "dispute"))
        ):
            rejected.append((event, "transition_not_allowed"))
            continue

        facts = dict(old.facts) if old else {}
        for field, value in patch.items():
            if value is None:
                facts.pop(field, None)
            else:
                facts[field] = value
        status: Status
        if event.kind == "proposal":
            status = "proposed"
        elif event.kind == "withdraw":
            status = "withdrawn"
        elif event.kind == "complete":
            status = "complete"
        elif event.kind == "dispute":
            status = "needs_review"
        else:
            status = "conditional" if "condition" in facts else "active"
        items[event.item] = Item(event.item, status, ref, facts, (*(old.history if old else ()), ref))
    return Replay(items, tuple(rejected))


def collect_windows(
    turns: Sequence[str], scan: Callable[[tuple[tuple[int, str], ...]], Sequence[Event]], *,
    max_chars: int = 4500, overlap: int = 2,
) -> tuple[Event, ...]:
    """Run the same structured reader on overlapping original-turn windows."""
    if max_chars < 1 or overlap < 0:
        raise ValueError("invalid_window_limits")
    if any(len(turn) > max_chars for turn in turns):
        raise ValueError("turn_exceeds_window")
    start = 0
    events: list[Event] = []
    while start < len(turns):
        stop = start + 1
        length = len(turns[start])
        while stop < len(turns) and length + len(turns[stop]) <= max_chars:
            length += len(turns[stop])
            stop += 1
        window = tuple((i, turns[i]) for i in range(start, stop))
        for event in scan(window):
            if not start <= event.turn < stop:
                raise ValueError("reader_event_outside_window")
            events.append(event)
        if stop == len(turns):
            break
        start = max(start + 1, stop - overlap)
    return tuple(events)


def terms(text: str) -> set[str]:
    result = set()
    for value in WORDS.findall(text.casefold()):
        if len(value) > 1 and "\u3400" <= value[0] <= "\u9fff":
            result.update(value[i:i + 2] for i in range(len(value) - 1))
        else:
            result.add(value)
    return result


def revision_context(turns: Sequence[str], item: Item, *, top: int = 4) -> tuple[tuple[int, str], ...]:
    """Retrieve later object matches plus one explicit-revision lead, not decisions."""
    if top <= 0:
        raise ValueError("invalid_retrieval_limit")
    docs = [terms(turn) for turn in turns]
    query = terms(item.facts["deliverable"].value)
    idf = {word: math.log((1 + len(docs)) / (1 + sum(word in doc for doc in docs))) + 1 for word in query}
    later = range(item.head.turn + 1, len(turns))
    weights = {i: sum(idf[word] for word in sorted(query & docs[i])) for i in later}
    matching = sorted((i for i in later if weights[i]), key=lambda i: (-weights[i], -i))[:top]
    marked = max((i for i in later if REVISION_SIGNALS.search(turns[i])), default=None)
    seed = {ref.turn for ref in item.history}
    if marked is not None:
        matching.append(marked)
    seed.update(j for i in matching for j in (i - 1, i, i + 1) if item.head.turn < j < len(turns))
    return tuple((i, turns[i]) for i in sorted(seed))
