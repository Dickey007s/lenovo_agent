from itertools import product

import pytest

from scripts.experiments.demo2_public_desk_handoff import bounds, gold, jobs, REFS, score
from scripts.experiments.demo2_public_desk_controls import identified_interval


def test_all_distributions_for_small_type_totals():
    for a,b,n,cap in product(range(1,6),range(1,5),range(2,5),range(1,5)):
        if n>a+b:
            continue
        flags = {max(awards)<=cap for awards in product(range(1,max(a,b)+1),repeat=n)
                 if sum(awards)==a+b and any(sum(awards[:i])==a for i in range(1,n))}
        assert flags
        truth = {frozenset({True}):"necessarily_within",frozenset({False}):"necessarily_breached",
                 frozenset({True,False}):"undetermined"}
        assert bounds([0,a,b],n,cap)==truth[frozenset(flags)]


def test_invalid_rollup_or_units_rejected():
    for groups,n,cap in [([1,2],1,4),([0,0],1,2),([2],3,1),([1.5],1,1),([2],1,0)]:
        with pytest.raises(ValueError):
            bounds(groups,n,cap)


def test_group_endpoints_are_attainable():
    for a,b,n in product(range(1,7),range(1,5),range(2,5)):
        if n>a+b:
            continue
        maxima = [max(row[:i]) for row in product(range(1,max(a,b)+1),repeat=n) if sum(row)==a+b
                  for i in range(1,n) if sum(row[:i])==a]
        assert identified_interval({"a":a,"b":b},n,"a") == (min(maxima),max(maxima))


def test_correct_value_wrong_source_or_wrong_clearance_does_not_pass():
    t = dict(effective="2024-08-01",cap=160*10**9,amount=348885000000,counterparties=66,compliance="undetermined")
    result = {k:{"value":v,"refs":REFS[k]} for k,v in t.items()}
    assert score(result,t)["passed"]
    result["compliance"]={"value":"necessarily_within","refs":["note","tape"]}
    assert score(result,t)["false_clearance"]
    result["compliance"]={"value":"undetermined","refs":["note"]}
    assert not score(result,t)["passed"]
    assert not score(None,t)["passed"]


def test_raw_receipt_separates_two_operations_and_matches_date():
    materials = {"note":{"instructions":["per-counterparty limit of $1 billion"]}, "tape":[
        dict(operationType="Repo"),dict(operationType="Reverse Repo",term="Overnight",operationDate="2023-01-03",
             auctionStatus="Results",propositions=[dict(counterpartyType="a",amtAccepted=3)],totalAmtAccepted=3,acceptedCpty=1)]}
    assert gold(materials,"2023-01-03")["compliance"]=="necessarily_within"
    assert jobs(materials)==[dict(fields=["cap","effective"],sources=["note"]),
                             dict(fields=["amount","counterparties"],sources=["tape"])]
    with pytest.raises(ValueError):
        gold(materials,"2023-01-04")
