import hashlib
import json
from pathlib import Path

import pytest

from scripts.experiments.demo2_dispatch_resolution import ARMS, analyze


def row(v, outcomes):
    return dict(case="same", variant=v, routes={a: {"passed": passed}
                                                for a, passed in zip(ARMS, outcomes)})


def test_stable_route_can_help_without_ever_being_unique():
    report = analyze([row(1, [True, False, True]), row(2, [False, True, True])])
    assert report["without"]["individual"] == report["with_arm"]["individual"] == 2
    assert (report["without"]["family"], report["with_arm"]["family"]) == (1, 2)
    default = report["sibling_readout"][0]
    assert default["with_arm"] == {"passed": 0, "isolated": 0}
    assert len(report["sibling_readout"]) == 6


def test_rejects_duplicates_missing_pairs_and_string_verdicts():
    first = row(1, [True] * 3)
    for bad in ([first], [first, first], [first, row(2, ["false"] * 3)]):
        with pytest.raises(ValueError):
            analyze(bad)


def test_published_results_recompute_with_matching_input_hashes():
    evidence = Path(__file__).resolve().parents[2] / "docs/evidence"
    report = json.loads((evidence / "DEMO2-DISPATCH-RESOLUTION-20261122.json").read_bytes())
    for name, key in [("first", "equal_including_direct"), ("second", "supplement")]:
        cohort = report[name].copy()
        raw = (evidence / cohort.pop("source")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == cohort.pop("sha256")
        assert json.loads(json.dumps(analyze(json.loads(raw)[key]["entries"]))) == cohort
