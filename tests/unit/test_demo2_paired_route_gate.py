from collections import defaultdict
from math import log
from pathlib import Path

import pytest

from scripts.experiments.demo2_evidence_partition import propose
from scripts.experiments.demo2_paired_route_gate import log_e, lower, replay


def test_split_interleaved_fields_preserves_joint_read_and_source_scope():
    fields = {"A_owner": ["approval", "minutes"], "B_net": ["invoice", "minutes"],
              "C_date": ["approval"], "D_tax": ["invoice", "tax"]}
    sizes = dict(approval=8, minutes=2, invoice=6, tax=2)
    row = propose(fields, sizes, together=[["B_net", "D_tax"]], context_cap=10)
    assert row["jobs"] == [dict(fields=["A_owner", "C_date"], sources=["approval", "minutes"]),
                           dict(fields=["B_net", "D_tax"], sources=["invoice", "minutes", "tax"])]
    assert row["duplicate_context"] == 2 and row["peak_context"] == 10
    assert set(row["merge_sources"]) == sizes.keys() and row["status"] == "candidate_only"
    assert propose(fields, sizes, context_cap=7)["status"] == "no_feasible_split"


def test_no_split_when_same_source_missing_or_joint():
    assert propose({"x": ["s"], "y": ["s"]}, {"s": 1}, context_cap=2)["status"] == "no_feasible_split"
    assert propose({"x": ["s"], "y": []}, {"s": 1}, context_cap=2)["status"] == "missing_source"
    assert propose({"x": ["a"], "y": ["b"]}, {"a": 1, "b": 1}, together=[["x", "y"]],
                   context_cap=2)["status"] == "no_feasible_split"


def test_positive_negative_controls_and_comparison_family():
    assert lower((0, 0, 0), 4) == -1
    assert 0.1 < lower((40, 2, 38), 4) < lower((40, 2, 38), 1)
    assert lower((0, 40, 40), 4) < 0
    assert lower((5, 0, 15), 4) > lower((5, 1, 14), 4)
    with pytest.raises(ValueError):
        log_e(2, -1, 3, 0)


@pytest.mark.parametrize("win,harm,margin", [(0.5, 0.5, 0.), (0.2, 0.2, 0.), (0.3, 0.2, 0.1)])
def test_null_probability_of_ever_crossing(win, harm, margin):
    # Exact path probabilities via recombination; paths stop at their first crossing.
    live, crossed = {(0, 0, 0): 1.}, 0.
    for _ in range(24):
        nxt = defaultdict(float)
        for state, p in live.items():
            for i, prob in enumerate((win, harm, 1.-win-harm)):
                if not prob:
                    continue
                new = tuple(x + (j == i) for j, x in enumerate(state))
                if log_e(*new, margin) >= log(20):
                    crossed += p*prob
                else:
                    nxt[new] += p*prob
        live = nxt
    assert 0 < crossed <= .05
    assert sum(live.values()) + crossed == pytest.approx(1)


def test_replay_matches_original_receipts():
    archive = Path(__file__).resolve().parents[2] / "docs/evidence/DEMO2-MEETINGBANK-RECEIPTS-20261122.zip"
    r = replay(archive)
    assert r["paired"] == 11 and len(r["excluded_initial_failure"]) == 1
    assert r["contrasts"]["reader_full"]["counts"] == [2, 0, 9]
    assert r["contrasts"]["material_keep"]["counts"] == [4, 0, 7]
    assert all(v["lower"] < 0 for v in r["contrasts"].values())
