import json
from copy import deepcopy

import pytest

from scripts.experiments.demo2_review_quality import checks, fixed
from scripts.experiments.pilot_demo2_v2_live import expected, replication_inputs
from scripts.experiments.replay_demo2_manifest_v2 import MANIFEST


@pytest.fixture
def task():
    manifest, _, _ = replication_inputs(json.loads(MANIFEST.read_bytes()), {})
    case = manifest["cases"][1]
    return fixed(case, manifest["sources"]), expected(case, manifest["sources"])


def test_only_exact_claims_pass(task):
    draft, truth = task
    assert all(checks(draft, truth).values())
    draft["claims"].append(deepcopy(draft["claims"][0]))
    assert not any(checks(draft, truth).values())
    assert not any(checks(None, truth).values())


def test_review_can_repair_or_damage_individual_dimensions(task):
    draft, truth = task
    assert truth["qualified_amount"][0] == 178
    draft["claims"][1]["anchors"].pop()
    assert checks(draft, truth)["qualified_amount.value"]
    assert not checks(draft, truth)["qualified_amount.sources"]
    draft["claims"][0]["value"] = True
    assert not checks(draft, truth)["minimum_amount.value"]
