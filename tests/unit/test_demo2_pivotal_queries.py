from itertools import product

import pytest

from scripts.experiments.demo2_pivotal_queries import Question, World, compile_queries


def run(questions, worlds, observed=None, budget=10, allowed=True):
    return compile_queries(questions, worlds, observed=observed or {}, budget=budget, allowed=allowed)


def selector_cases():
    names = ("controlling_version", "draft_receipt", "final_receipt")
    worlds = tuple(
        World(draft if version == "draft" else final, (version, draft, final))
        for version, draft, final in product(("draft", "final"), ("match", "mismatch"), ("match", "mismatch"))
    )
    return tuple(map(Question, names)), worlds


def test_version_first_needs_two_checks_instead_of_three():
    qs, worlds = selector_cases()
    result = run(qs, worlds, budget=3)
    assert result.status == "candidate"
    assert result.static_questions == tuple(q.key for q in qs)
    assert result.static_units == 3
    assert result.adaptive.worst_units == 2
    assert result.adaptive.question == "controlling_version"
    assert [(a, p.question) for a, p in result.adaptive.branches] == [
        ("draft", "draft_receipt"), ("final", "final_receipt")
    ]


def test_budget_keeps_only_feasible_path_and_insufficient_is_not_missing_evidence():
    qs, worlds = selector_cases()
    assert run(qs, worlds, budget=1).status == "over_budget"
    result = run(qs, worlds, budget=2)
    assert result.status == "candidate"
    assert result.static_questions is None
    assert result.static_units == 3


def test_new_verified_fact_can_skip_checks_but_invalid_fact_cannot():
    qs, worlds = selector_cases()
    assert run(qs, worlds, {"controlling_version": "other"}).status == "contradiction"
    branch = run(qs, worlds, {"controlling_version": "final"})
    assert branch.adaptive.question == "final_receipt"
    settled = run(qs, worlds, {"draft_receipt": "match", "final_receipt": "match"}, budget=0)
    assert settled.status == "stable"
    assert settled.adaptive.decision == "match"


def test_joint_information_matters_even_without_one_step_resolution():
    qs = (Question("exception_scope"), Question("version_match"))
    worlds = tuple(
        World("same" if a == b else "different", (a, b))
        for a, b in product(("yes", "no"), repeat=2)
    )
    for name in ("exception_scope", "version_match"):
        assert len(run(qs, worlds, {name: "yes"}, budget=1).possible) == 2
    assert run(qs, worlds).static_questions == ("exception_scope", "version_match")
    assert run(qs, worlds).adaptive.worst_units == 2


def test_correlated_mirrors_do_not_supply_two_independent_receipts():
    qs = (Question("minutes"), Question("copied_digest"), Question("signed_receipt", available=False))
    worlds = (
        World("met", ("mentioned", "mentioned", "valid")),
        World("unresolved", ("mentioned", "mentioned", "missing")),
    )
    assert run(qs, worlds).status == "unresolvable"
    assert run(qs, worlds, allowed=False).status == "blocked"


def test_weighted_plan_can_prefer_two_small_queries():
    qs = (Question("package", 6), Question("scope", 2), Question("version", 2))
    worlds = tuple(
        World(f"{a}-{b}", (f"{a}.{b}", a, b)) for a, b in product(("x", "y"), repeat=2)
    )
    plan = run(qs, worlds, budget=4)
    assert plan.static_questions == ("scope", "version")
    assert plan.adaptive.worst_units == 4


def test_malformed_contract_rejected():
    with pytest.raises(ValueError):
        run((Question("version"), Question("version")), (World("closed", ("1", "2")),))
    with pytest.raises(ValueError):
        run((Question("version"),), (World("closed", ("1",)),), {"different_key": "1"})
    with pytest.raises(ValueError):
        run((Question("version"),), (World("closed", ("1",)),), budget=True)


def test_policy_resolves_every_world_in_all_256_three_binary_fact_tables():
    def unary(rows, indices):
        return len({w.decision for w in rows}) == 1 or any(
            all(len({w.decision for w in rows if w.answers[i] == v}) <= 1 for v in ("0", "1"))
            for i in indices
        )

    qs = tuple(map(Question, ("x", "y", "z")))
    assignments = tuple(product(("0", "1"), repeat=3))
    for labels in product(("A", "B"), repeat=8):
        worlds = tuple(World(label, a) for label, a in zip(labels, assignments, strict=True))
        p = run(qs, worlds)
        max_spent = 0
        for w in worlds:
            cur, spent = p.adaptive, 0
            keys = set()
            while cur.question is not None:
                assert cur.question not in keys
                keys.add(cur.question)
                cur = dict(cur.branches)[w.answers["xyz".index(cur.question)]]
                spent += 1
            assert cur.decision == w.decision
            max_spent = max(max_spent, spent)
        static_oracle = sum(
            any(labels[j] != labels[j ^ bit] for j in range(8))
            for bit in (4, 2, 1)
        )
        if not static_oracle:
            depth_oracle = 0
        elif unary(worlds, range(3)):
            depth_oracle = 1
        elif any(
            all(unary([w for w in worlds if w.answers[i] == v], set(range(3)) - {i}) for v in ("0", "1"))
            for i in range(3)
        ):
            depth_oracle = 2
        else:
            depth_oracle = 3
        assert max_spent == p.adaptive.worst_units == depth_oracle
        assert p.static_units == static_oracle
