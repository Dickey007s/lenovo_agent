import json
from graphlib import CycleError

import pytest

from scripts.experiments.demo2_structure_outcomes import ROOT, audit, plan_layers, replay


def unit(name, refs, parents=()):
    return {"unit_id": name, "depends_on": list(parents), "input_file_refs": refs}


def test_files_reassigned_between_layers_are_not_same_layer_duplicates():
    layers = plan_layers([unit("c", ["x", "y"], ["a", "b"]), unit("b", ["x", "z"]), unit("a", ["x", "y", "y"])])
    assert layers[0] == {"units": ["a", "b"], "unique_sources": 3, "within_layer_repeat_assignments": 1,
                         "sources_already_assigned_in_earlier_layers": 0}
    assert layers[1]["within_layer_repeat_assignments"] == 0
    assert layers[1]["sources_already_assigned_in_earlier_layers"] == 2


@pytest.mark.parametrize("units,error", [
    ([unit("a", ["x"], ["b"])], ValueError),
    ([unit("a", ["x"], ["a"])], CycleError),
    ([unit("a", ["x"]), unit("a", ["y"])], ValueError),
])
def test_do_not_invent_an_order(units, error):
    with pytest.raises(error):
        plan_layers(units)


def test_replay_is_the_published_archive_and_does_not_count_snapshots_as_runs():
    evidence = replay()
    assert evidence == json.loads((ROOT / "docs/evidence/DEMO2-PLAN-LAYERS-20261122.json").read_text(encoding="utf-8"))
    assert len(evidence["cases"]) == 8
    assert len(evidence["earlier_not_counted"]) == 1
    paired = [c for c in evidence["cases"] if c["instruction_source_dependency_key"].startswith("79695783ac")]
    assert sorted(c["recorded_adopted_returns"] for c in paired) == [0, 1, 1, 2]


def test_ledger_mismatch_is_not_an_observed_layer():
    source = ROOT / "docs/reports/demo12-outcomes-20260922/live/swarm_readonly-154403/snapshot.json"
    r = json.loads(source.read_bytes())
    a = audit(r)
    r["plan"]["units"].reverse()
    assert audit(r)["instruction_source_dependency_key"] == a["instruction_source_dependency_key"]
    r["work_units"][0]["approved_file_refs"] = []
    b = audit(r)
    assert b["ledger_join"] == "not_matched"
    assert all("recorded_attempts" not in layer for layer in b["layers"])
    assert b["recorded_attempts"] == a["recorded_attempts"]
