from itertools import product
from math import comb

import pytest

from scripts.experiments.demo2_quality_power import critical, plan, power_series


def test_exact_discordant_threshold_and_boundary():
    assert [critical(d) for d in range(6)] == [1, 2, 3, 4, 5, 5]
    for d in range(75):
        k = critical(d)
        assert 20 * sum(comb(d,i) for i in range(k,d+1)) <= 2**d
        assert 20 * sum(comb(d,i) for i in range(k-1,d+1)) > 2**d


def test_unconditional_power_matches_enumeration_of_all_small_paired_samples():
    prob = {1:0.25, -1:0.05, 0:0.7}
    exact = 0
    for sample in product(prob, repeat=7):
        w, l = sample.count(1), sample.count(-1)
        if 20 * sum(comb(w+l,i) for i in range(w,w+l+1)) <= 2**(w+l):
            exact += prob[1]**w * prob[-1]**l * prob[0]**(7-w-l)
    assert list(power_series(.25,.05,7))[-1] == pytest.approx(exact)


def test_ties_null_and_frozen_budget():
    assert not any(power_series(0,0,60))
    assert max(power_series(.25,.25,80)) <= .05
    assert plan(.25,.05,cap=6)["first"] is None
    result = plan(.25,.05)["first"]
    assert result["scheduled_model_calls"] == 9*result["meetings"]
    assert result["both_power_lower_bound"] >= .80
    assert max(power_series(.25,.05,result["meetings"]-1)) < .90
    with pytest.raises(ValueError):
        list(power_series(.7,.5,30))
