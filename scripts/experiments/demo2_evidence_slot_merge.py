"""Read-only research merge: adopt one verified evidence slot, never a replacement draft."""

from dataclasses import dataclass, replace
import json


Proof = tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Ledger:
    subject: str
    source_revision: str
    version: int = 0
    slots: tuple[tuple[str, Proof], ...] = ()


@dataclass(frozen=True)
class Lease:
    subject: str
    source_revision: str
    ledger_version: int
    slot: str


def issue(ledger: Ledger, slot: str) -> Lease:
    return Lease(ledger.subject, ledger.source_revision, ledger.version, slot)


def decode_reply(raw: str | None):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate JSON key")
        return obj

    if isinstance(raw, str):
        try:
            result = json.loads(raw, object_pairs_hook=unique)
            return result if isinstance(result, dict) else None
        except (ValueError, RecursionError):
            return None
    return None


def merge(ledger: Ledger, lease: Lease, proposal, *, trusted_proof: Proof | None):
    """trusted_proof is resolved by the source adapter for this exact lease, never by the writer."""
    if (lease.subject, lease.source_revision, lease.ledger_version) != (
        ledger.subject, ledger.source_revision, ledger.version,
    ):
        return ledger, "stale_or_wrong_scope"
    if trusted_proof is None:
        return ledger, "no_authoritative_proof"
    if not isinstance(proposal, dict) or set(proposal) != {"slot", "cells"} or proposal["slot"] != lease.slot:
        return ledger, "invalid_patch"
    cells = proposal["cells"]
    if not isinstance(cells, dict) or not cells or any(type(r) is not str or type(v) is not str for r, v in cells.items()):
        return ledger, "invalid_patch"
    chosen = tuple(sorted(cells.items()))
    if chosen != tuple(sorted(trusted_proof)):
        return ledger, "incomplete_or_wrong_evidence"
    slots = dict(ledger.slots)
    if lease.slot in slots:
        return ledger, "unchanged" if slots[lease.slot] == chosen else "verified_conflict"
    slots[lease.slot] = chosen
    return replace(ledger, version=ledger.version + 1, slots=tuple(sorted(slots.items()))), "accepted"
