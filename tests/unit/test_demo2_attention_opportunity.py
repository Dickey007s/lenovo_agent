from fractions import Fraction
from itertools import permutations

import pytest

from scripts.experiments.demo2_attention_opportunity import opportunities
from scripts.experiments.demo2_attention_notice import archive_cases, schedule


@pytest.mark.parametrize("m,k",[(0,2),(1,2),(2,2),(3,2),(4,2),(2,0),(1,4)])
def test_exact_opportunity_matches_every_shared_priority(m,k):
    labels={"a":"value","b":"citation","c":"okay","d":"value"}
    nominated=list(labels)[:m]
    expected,same=opportunities(labels,nominated,k)
    orders=list(permutations(labels))
    stats={key:[] for key in expected}; overlaps=[]
    for order in orders:
        base=set(order[:k])
        promoted=set(sorted(order,key=lambda s:s not in nominated)[:k])
        overlaps.append(promoted==base)
        for label in stats:
            stats[label].append(sum(labels[s]==label for s in promoted)-sum(labels[s]==label for s in base))
    assert same==Fraction(sum(overlaps),len(orders))
    for label,diffs in stats.items():
        assert expected[label]["difference"]==Fraction(sum(diffs),len(orders))


def test_null_contrast_cannot_be_rescued_by_a_new_draw():
    cases=archive_cases()
    readings={c["id"]:c["draft"] for c in cases}
    p=schedule(cases,readings)
    assert p["disputed"]==[] and not p["distinct"] and len(p["random"])==2
    readings["corrected"]={**readings["corrected"],"参与方式":{"值":"远程","据":["J1","J4"]}}
    p=schedule(cases,readings)
    assert p["disputed"]==["corrected/参与方式"] and p["displaced"]==0
    readings["new_round"]=None
    with pytest.raises(ValueError):
        schedule(cases,readings)


def test_unknown_population_is_not_a_zero_effect():
    with pytest.raises(ValueError):
        opportunities({},[],0)
    with pytest.raises(ValueError):
        opportunities({"1":"okay"},["unseen"],1)
