from fractions import Fraction

import pytest

from scripts.experiments.demo2_certified_delegation import (
    Action,
    EvidenceWorld,
    Sample,
    compare,
    solve,
    terminal_after,
)

WORLDS = (
    EvidenceWorld("deliver", (("x", "valid"),)),
    EvidenceWorld("hold", (("x", "invalid"),)),
)
VALID = WORLDS[0].values
MISS = ()
SELF = Action("same", frozenset({"x"}), 1)
REREAD = Action("reread", frozenset({"x"}), 1)
ISO = Action("isolate", frozenset({"x"}), 1, delegated=True)


def solve_test(actions, samples, budget=2, **kwargs):
    return solve(WORLDS, actions, samples, observed=kwargs.get("observed", {}),
                 budget=budget, authorized=kwargs.get("authorized", True))


def test_conditional_rescue_uses_joint_not_marginal_rates():
    samples = (Sample(0, (VALID, VALID, VALID)),) * 2 + (
        Sample(0, (VALID, VALID, MISS)), Sample(0, (MISS, MISS, VALID)),
    )
    # All three pass 3/4 as first calls. Repeating the correlated reader cannot rescue.
    comparison = compare(WORLDS, (SELF, REREAD, ISO), samples,
                         observed={}, budget=2, authorized=True)
    policy = comparison.candidate
    assert comparison.estimated_gain == Fraction(1, 4)
    assert comparison.baseline.certification == Fraction(3, 4)
    assert policy.action in {"same", "reread"}
    assert policy.certification == 1
    assert policy.delegated_calls == Fraction(1, 4)
    assert policy.expected_units == Fraction(5, 4)
    assert terminal_after(policy, dict(VALID)).decision == "deliver"
    retry = terminal_after(policy, {})
    assert retry.action == "isolate"
    assert terminal_after(retry, dict(VALID)).decision == "deliver"


def test_shared_failure_does_not_become_evidence_or_justify_repeat():
    samples = (Sample(0, (VALID, VALID)),) * 3 + (Sample(0, (MISS, MISS)),)
    policy = solve_test((SELF, ISO), samples)
    assert policy.action == "same"
    assert policy.certification == Fraction(3, 4)
    assert policy.expected_units == 1
    assert not terminal_after(policy, {}).decision
    assert not terminal_after(policy, {}).action


def test_calibration_absence_does_not_remove_a_possible_world():
    assert not solve_test((SELF,), (Sample(0, (MISS,)),)).decision
    policy = solve_test((SELF,), (Sample(0, (VALID,)),), budget=0)
    assert policy.action is None and policy.decision is None
    assert solve_test((), (), observed={"x": "invalid"}).decision == "hold"


def test_scope_budget_and_unseen_reply():
    blocked = Action("outside", frozenset({"x"}), 1, allowed=False)
    expensive = Action("expensive", frozenset({"x"}), 3)
    assert not solve_test((blocked, expensive), (Sample(0, (VALID, VALID)),)).action
    policy = solve_test((SELF,), (Sample(0, (VALID,)),))
    assert not terminal_after(policy, {"x": "novel"}).decision
    assert not solve_test((SELF,), (), authorized=False, observed=dict(VALID)).decision


def test_rejects_uncertified_samples_and_out_of_scope_cross_writes():
    with pytest.raises(ValueError, match="not certified"):
        solve_test((SELF,), (Sample(1, (VALID,)),))
    with pytest.raises(ValueError, match="not certified"):
        solve_test((SELF,), (Sample(0, ((("out_of_scope", "x"),),)),))


def test_joint_package_does_not_certify_only_one_of_two_needed_reads():
    worlds = tuple(
        EvidenceWorld("deliver" if x == y == "ok" else "hold", (("x", x), ("y", y)))
        for x in ("ok", "bad") for y in ("ok", "bad")
    )
    actions = (
        Action("one", frozenset({"x"}), 1),
        Action("combined", frozenset({"x", "y"}), 2, delegated=True),
    )
    receipt = worlds[0].values
    samples = (Sample(0, ((receipt[0],), receipt)),)
    def propose(budget):
        return solve(worlds, actions, samples, observed={}, budget=budget, authorized=True)
    assert propose(1).action is None
    assert propose(2).action == "combined"
    assert terminal_after(propose(2), dict(receipt)).decision == "deliver"
