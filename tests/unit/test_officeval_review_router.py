import pytest

from scripts.experiments.officeval_review_router import Pair, choose_review


def route(gains, *, source=True, task="new"):
    rows = tuple(Pair(str(i), "preservation", 0.5, 0.5 + g) for i, g in enumerate(gains))
    return choose_review(task, "preservation", source, rows)


def test_review_requires_repeatable_advantage():
    mode, gain = route([0.2, 0.1, 0.3])
    assert mode == "independent_review" and gain == pytest.approx(0.15)
    assert route([0.5, -0.1, 0])[0] == "self_review"
    assert route([0.1, 0.2], source=True) == ("self_review", None)
    assert route([0.1] * 3, source=False) == ("self_review", None)


def test_no_test_labels_or_invalid_scores():
    with pytest.raises(ValueError):
        route([0.1] * 3, task="0")
    with pytest.raises(ValueError):
        route([float("nan")] * 3)
    pair = Pair("dev", "cross_source", 0.5, 1)
    with pytest.raises(ValueError):
        choose_review("new", None, False, (pair, pair))
