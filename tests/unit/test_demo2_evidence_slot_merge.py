from dataclasses import replace
import json

from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog
from scripts.experiments.demo2_attachment_slot_study import evaluate, make_cases, source_proof, view_packets
from scripts.experiments.demo2_evidence_slot_merge import Ledger, decode_reply, issue, merge


FIRST = (("F:A14", "F17"), ("F:J14", "通过"))
SECOND = (("C:A14", "F17"), ("C:G14", "部分通过"))
LEDGER = Ledger("F17", "original", 4, (("functional", FIRST),))
PATCH = {"slot": "compatibility", "cells": dict(SECOND)}


def test_merge_retains_unrelated_slots_and_rejects_stale_patch():
    lease = issue(LEDGER, "compatibility")
    updated, state = merge(LEDGER, lease, PATCH, trusted_proof=SECOND)
    assert state == "accepted" and updated.version == 5
    assert dict(updated.slots) == {"functional": FIRST, "compatibility": SECOND}
    assert LEDGER.slots == (("functional", FIRST),)
    for changed in (updated, replace(LEDGER, source_revision="other"), replace(LEDGER, subject="F16")):
        assert merge(changed, lease, PATCH, trusted_proof=SECOND) == (changed, "stale_or_wrong_scope")


def test_scope_missing_proof_and_duplicates_rejected():
    lease = issue(LEDGER, "compatibility")
    assert merge(LEDGER, lease, PATCH, trusted_proof=None) == (LEDGER, "no_authoritative_proof")
    assert merge(LEDGER, lease, {**PATCH, "functional": {}}, trusted_proof=SECOND) == (LEDGER, "invalid_patch")
    assert merge(LEDGER, lease, {**PATCH, "slot": "functional"}, trusted_proof=SECOND) == (LEDGER, "invalid_patch")
    assert merge(LEDGER, lease, {**PATCH, "cells": {"C:G14": "部分通过"}}, trusted_proof=SECOND) == (
        LEDGER, "incomplete_or_wrong_evidence",
    )
    assert decode_reply('{"slot":"compatibility","cells":{"C:G14":"bad","C:G14":"部分通过"}}') is None


def test_already_verified_never_overwritten_even_if_new_proof_disagrees():
    verified, _ = merge(LEDGER, issue(LEDGER, "compatibility"), PATCH, trusted_proof=SECOND)
    other = (("C:A14", "F17"), ("C:G14", "通过"))
    assert merge(verified, issue(verified, "compatibility"), PATCH, trusted_proof=SECOND) == (verified, "unchanged")
    assert merge(verified, issue(verified, "compatibility"), {**PATCH, "cells": dict(other)}, trusted_proof=other) == (
        verified, "verified_conflict",
    )


def test_real_attachments_clean_and_masked_hold_use_same_read_contract():
    packets, _ = view_packets(BenchmarkWorkspaceCatalog())
    real, masked = list(make_cases(packets))[-2:]
    assert dict(source_proof(real["packet"], "functional"))["F:J15"] == "通过"
    assert sum(v != "通过" and ref[2] != "A" for ref, v in source_proof(real["packet"], "compatibility")) == 4
    assert source_proof(masked["packet"], "compatibility") is None
    draft = {slot: dict(source_proof(real["packet"], slot)) for slot in ("functional", "compatibility")}
    captures = {"draft": {"raw": json.dumps(draft)},
                **{a: {"raw": json.dumps({"slot": "compatibility", "cells": draft["compatibility"]})}
                   for a in ("self", "blind")}}
    evaluated = evaluate(real, captures)
    assert evaluated["draft"] == evaluated["program"] == evaluated["reviews"]["self"]["stress_summary"]
    rejected = evaluate(masked, captures)
    assert rejected["reviews"]["blind"]["unsupported_attempt"]
    assert rejected["reviews"]["blind"]["summary"] == {"functional_verified": True, "compatibility_verified": False, "abnormal": None}
