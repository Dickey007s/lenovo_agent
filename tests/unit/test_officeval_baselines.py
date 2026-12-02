"""Unit tests for classic Multi-Agent baselines (`plan_exec`, `actor_critic`, `homo_bon`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "experiments"))

from officeval_dcera.baselines import (  # noqa: E402
    CRITIQUE_TOOL,
    PICK_TOOL,
    PLAN_TOOL,
    normalize_critique_payload,
    normalize_plan_payload,
)


def test_baseline_tool_schemas_are_well_formed() -> None:
    assert PLAN_TOOL["function"]["name"] == "submit_execution_plan"
    assert set(PLAN_TOOL["function"]["parameters"]["required"]) == {"overall_goal", "subtasks"}

    assert CRITIQUE_TOOL["function"]["name"] == "submit_critique"
    assert set(CRITIQUE_TOOL["function"]["parameters"]["required"]) == {"passed", "feedback", "concrete_fixes"}

    assert PICK_TOOL["function"]["name"] == "submit_best_of_pick"
    assert PICK_TOOL["function"]["parameters"]["properties"]["winner"]["enum"] == ["1", "2"]


def test_normalize_plan_payload_clamps_to_max_subtasks_and_handles_empty() -> None:
    raw = {
        "overall_goal": "Build financial deck",
        "subtasks": [
            {"subtask_id": "s1", "goal": "Calc metrics", "instructions": "Compute totals", "target_files": ["metrics.xlsx"]},
            {"subtask_id": "s2", "goal": "Charts", "instructions": "Plot series"},
            {"subtask_id": "s3", "goal": "Slides", "instructions": "Build deck"},
            {"subtask_id": "s4", "goal": "Extra ignored", "instructions": "Should be truncated"},
        ],
    }
    norm = normalize_plan_payload(raw, "Fallback instruction", max_subtasks=3)
    assert norm["overall_goal"] == "Build financial deck"
    assert len(norm["subtasks"]) == 3
    assert [s["subtask_id"] for s in norm["subtasks"]] == ["s1", "s2", "s3"]
    assert norm["subtasks"][0]["target_files"] == ["metrics.xlsx"]

    fallback = normalize_plan_payload(None, "Create report.docx from notes.txt", max_subtasks=3)
    assert len(fallback["subtasks"]) == 1
    assert "Create report.docx" in fallback["subtasks"][0]["instructions"]


def test_normalize_critique_payload_handles_malformed_and_valid() -> None:
    malformed = normalize_critique_payload(None)
    assert malformed["passed"] is False
    assert len(malformed["concrete_fixes"]) == 1

    partial = normalize_critique_payload({"passed": False, "feedback": "Missing chart title on slide 2"})
    assert partial["passed"] is False
    assert partial["concrete_fixes"] == ["Missing chart title on slide 2"]

    ok = normalize_critique_payload({"passed": True, "feedback": "All good", "concrete_fixes": []})
    assert ok["passed"] is True
    assert ok["concrete_fixes"] == []


def test_runner_cli_accepts_new_baseline_arms(monkeypatch, tmp_path: Path) -> None:
    from officeval_dcera import runner

    seen_args = {}

    def fake_run_one(
        task_id: str,
        arm: str,
        out_root: Path,
        budget: int,
        model_override: str | None,
        **kwargs,
    ):
        seen_args[arm] = {
            "task_id": task_id,
            "arm": arm,
            "out_root": out_root,
            "budget": budget,
            "model_override": model_override,
            **kwargs,
        }
        payload = {
            "task_id": task_id,
            "arm": arm,
            "model": model_override,
            "status": "submitted",
            "files": {"out.docx": "abc"},
            "calls_used": 3,
            "max_calls": budget,
            "total_tokens": 1000,
            "prompt_tokens": 800,
            "completion_tokens": 200,
            "elapsed_ms": 500,
            "receipts": [{"model": "deepseek-v4.1-flash"}],
        }
        rdir = out_root / arm / task_id
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "result.json").write_text(json.dumps(payload), encoding="utf-8")
        return payload

    monkeypatch.setattr(runner, "run_one", fake_run_one)
    monkeypatch.setattr(runner, "grade_new", lambda *args, **kwargs: {"normalized": 0.625, "earned": 5.0, "possible": 8.0})
    monkeypatch.setattr(runner, "_cleanup_wsl_keepalive", lambda: None)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "runner.py",
            "--out",
            str(tmp_path),
            "--tasks",
            "officeval_078",
            "--arms",
            "plan_exec",
            "actor_critic",
            "homo_bon",
            "--budget",
            "20",
            "--model",
            "deepseek-v4.1-flash",
            "--thinking",
            "enabled",
            "--concurrency",
            "1",
            "--grade",
        ],
    )
    runner.main()

    assert set(seen_args.keys()) == {"plan_exec", "actor_critic", "homo_bon"}
    summary = json.loads((tmp_path / "summary.json").read_text(encoding="utf-8"))
    assert summary["arms"]["plan_exec"]["mean_score"] == 62.5
    assert summary["arms"]["actor_critic"]["mean_score"] == 62.5
    assert summary["arms"]["homo_bon"]["mean_score"] == 62.5
