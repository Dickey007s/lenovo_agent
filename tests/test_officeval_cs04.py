import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/experiments/officeval_cs04_run.py"
SPEC = importlib.util.spec_from_file_location("officeval_cs04_run", SCRIPT)
cs04 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cs04)

V3_SCRIPT = Path(__file__).resolve().parents[1] / "scripts/experiments/officeval_cs04_v3.py"
V3_SPEC = importlib.util.spec_from_file_location("officeval_cs04_v3", V3_SCRIPT)
cs04_v3 = importlib.util.module_from_spec(V3_SPEC)
V3_SPEC.loader.exec_module(cs04_v3)


def test_v3_does_not_silently_deduplicate_frozen_actions():
    frozen = {"code": '{"actions":[{"id":"q6_chart"},{"id":"q6_chart"},{"id":"q9_chart"}]}' }
    actions = cs04_v3.actions_for(frozen)
    assert [x["id"] for x in actions] == ["q6_chart", "q6_chart", "q9_chart"]


def test_gate_rejects_regression_even_when_owned_requirement_improves():
    before = [
        {"id": "owned", "state": "wrong", "progress": 0.4, "protected": True},
        {"id": "already_correct", "state": "correct", "progress": 1.0, "protected": True},
    ]
    after = [
        {"id": "owned", "state": "correct", "progress": 1.0, "protected": True},
        {"id": "already_correct", "state": "wrong", "progress": 0.2, "protected": True},
    ]
    result = cs04.commit_gate("officeval_089", before, after, ["owned"], {"saved": ["book.xlsx"]}, {"ok": True})
    assert result["newly_correct"] == ["owned"]
    assert result["regressed"] == ["already_correct"]
    assert result["accepted"] is False
