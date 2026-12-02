"""Unit tests for Demo 2 live OmegaUse-OfficeVal execution & WorkflowGraph projection."""

from __future__ import annotations

from pathlib import Path

from services.api.app.application.officeval_live_runtime import (
    LiveRunStartRequest,
    OfficeValLiveRun,
    OfficeValLiveRuntime,
    build_live_workflow_graph,
    list_live_tasks,
)


def test_list_live_tasks_returns_curated_fast_tasks_with_profiles() -> None:
    tasks = list_live_tasks()
    assert len(tasks) >= 6
    ids = {t["task_id"] for t in tasks}
    assert {"officeval_060", "officeval_067", "officeval_090", "officeval_070"}.issubset(ids)
    for t in tasks:
        assert t["instruction"]
        assert t["input_files"]
        assert t["input_profile"]["file_count"] >= 1


def test_build_live_workflow_graph_single_fast_path_vs_multi_escalation(tmp_path: Path) -> None:
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    (in_dir / "deck.pptx").write_bytes(b"placeholder")

    # Even with force_multi_agent=True, BEFORE invariant_gate runs (decision=None),
    # graph MUST start as 1-agent path without premature multi-agent waves.
    pending_gate = OfficeValLiveRun(
        run_id="ovlive-test000",
        task_id="officeval_060",
        title="PPT 重排",
        file_type="PPT",
        labor_hours=0.08,
        instruction="重排第4页",
        force_multi_agent=True,
        max_worker_calls=24,
        run_dir=tmp_path / "run0",
        input_dir=in_dir,
        status="running",
        stage="worker_a",
        decision=None,
        input_profile={"file_count": 1, "file_types": ["pptx"], "slides": 5},
    )
    g_pending = build_live_workflow_graph(pending_gate)
    assert [n["node_id"] for n in g_pending["nodes"]] == ["intake", "worker_a", "invariant_gate"]
    assert g_pending["state"]["agent_count"] == 1
    assert g_pending["state"]["delegated_count"] == 0
    assert len(g_pending["waves"]) == 1

    base = OfficeValLiveRun(
        run_id="ovlive-test001",
        task_id="officeval_060",
        title="PPT 重排",
        file_type="PPT",
        labor_hours=0.08,
        instruction="重排第4页",
        force_multi_agent=False,
        max_worker_calls=24,
        run_dir=tmp_path / "run",
        input_dir=in_dir,
        status="completed",
        stage="deliver",
        decision="single_fast_path",
        decision_reason="3/3 项不变量全部通过，单路放行",
        input_profile={"file_count": 1, "file_types": ["pptx"], "slides": 5},
        worker_a={"calls_used": 3, "done_flag": True, "tokens": 21000, "out_files": ["deck.pptx"]},
        invariant_gate={
            "checked_count": 3,
            "violation_count": 0,
            "checks": [{"passed": True, "label": "F01"}, {"passed": True, "label": "F02"}, {"passed": True, "label": "F03"}],
        },
        output_files=["deck.pptx"],
    )
    g_single = build_live_workflow_graph(base)
    assert g_single["version"] == "workflow-graph.v1"
    assert [n["node_id"] for n in g_single["nodes"]] == ["intake", "worker_a", "invariant_gate", "deliver"]
    assert g_single["state"]["agent_count"] == 1
    assert g_single["state"]["delegated_count"] == 0
    assert len(g_single["waves"]) == 1
    assert all(len(n["assessment"]["dimensions"]) == 8 for n in g_single["nodes"])

    multi = OfficeValLiveRun(
        run_id="ovlive-test002",
        task_id="officeval_036",
        title="表格提取",
        file_type="Word+PDF",
        labor_hours=3.0,
        instruction="整理收支记录",
        force_multi_agent=False,
        max_worker_calls=24,
        run_dir=tmp_path / "run2",
        input_dir=in_dir,
        status="completed",
        stage="deliver",
        decision="escalate_multi_agent",
        decision_reason="检测到表格丢失，升级多 Agent",
        input_profile={"file_count": 2, "file_types": ["docx", "pdf"], "tables": 3},
        worker_a={
            "calls_used": 6,
            "done_flag": False,
            "tokens": 45000,
            "out_files": ["out.docx"],
            "steps": [{"turn": 1, "done_flag": False, "out_files": ["out.docx"], "alarms": ["table_drop"], "tokens_total": 45000}],
        },
        worker_b={
            "calls_used": 5,
            "done_flag": True,
            "tokens": 42000,
            "out_files": ["out.docx"],
            "steps": [{"turn": 1, "done_flag": True, "out_files": ["out.docx"], "alarms": [], "tokens_total": 42000}],
        },
        invariant_gate={
            "checked_count": 3,
            "violation_count": 2,
            "checks": [{"passed": True, "label": "F01"}, {"passed": False, "label": "F02"}],
        },
        judge={"winner": "B", "reason": "B 保留了全部 3 张表"},
        output_files=["out.docx"],
    )
    g_multi = build_live_workflow_graph(multi)
    assert [n["node_id"] for n in g_multi["nodes"]] == [
        "intake",
        "worker_a",
        "invariant_gate",
        "worker_b",
        "semantic_diff",
        "visual_judge",
        "deliver",
    ]
    # Parallel fan-out from invariant_gate to worker_b + semantic_diff, converging at visual_judge
    edge_pairs = {(e["source"], e["target"]) for e in g_multi["edges"]}
    assert ("invariant_gate", "worker_b") in edge_pairs
    assert ("invariant_gate", "semantic_diff") in edge_pairs
    assert ("worker_b", "visual_judge") in edge_pairs
    assert ("semantic_diff", "visual_judge") in edge_pairs
    assert g_multi["state"]["agent_count"] == 3
    assert g_multi["state"]["delegated_count"] == 2
    assert len(g_multi["waves"]) == 3


def test_live_runtime_safe_download_and_serialization(tmp_path: Path) -> None:
    req = LiveRunStartRequest(task_id="officeval_060")
    assert req.max_worker_calls == 60

    rt = OfficeValLiveRuntime(runs_root=tmp_path / "runs")
    snap = rt.start_run("officeval_060", force_multi_agent=True)
    rid = snap["run_id"]
    assert snap["model"] == "deepseek-v4.1-flash"
    assert snap["workflow"]["state"]["status"] == "running"
    assert snap["workflow"]["state"]["agent_count"] == 1
    assert [n["node_id"] for n in snap["workflow"]["nodes"]] == ["intake", "worker_a", "invariant_gate"]
    assert snap["routing_tradeoff"]["active_agent_count"] == 1
    assert snap["current_activity"]
    assert snap["input_files"]
    assert rt.resolve_download(rid, "input", "../secret.txt") is None
    assert rt.resolve_download(rid, "unknown_scope", snap["input_files"][0]["name"]) is None
    assert rt.resolve_download(rid, "input", snap["input_files"][0]["name"]) is not None
    # Verify per-turn step telemetry serializes cleanly on run snapshots
    with rt._lock:
        run_obj = rt._runs[rid]
        run_obj.worker_a = {
            "calls_used": 2,
            "done_flag": True,
            "tokens": 12000,
            "out_files": ["deck.pptx"],
            "alarms": [],
            "steps": [{"turn": 1, "done_flag": False, "out_files": [], "alarms": [], "tokens_total": 5000}, {"turn": 2, "done_flag": True, "out_files": ["deck.pptx"], "alarms": [], "tokens_total": 12000}],
        }
    fetched = rt.get_run(rid)
    assert fetched is not None
    assert len(fetched["decision_variables"]["worker_a"]["steps"]) == 2
    stopped = rt.stop_run(rid)
    assert stopped is not None


def test_cors_origins_pairs_localhost_and_loopback_ip() -> None:
    from services.api.app.config import Settings

    s1 = Settings(api_cors_origins="http://localhost:3000")
    assert "http://localhost:3000" in s1.cors_origins
    assert "http://127.0.0.1:3000" in s1.cors_origins

    s2 = Settings(api_cors_origins="http://127.0.0.1:3000")
    assert "http://localhost:3000" in s2.cors_origins
    assert "http://127.0.0.1:3000" in s2.cors_origins


def test_live_runtime_persists_and_recovers_legacy_runs(tmp_path: Path) -> None:
    runs_root = tmp_path / "runs"
    rt1 = OfficeValLiveRuntime(runs_root=runs_root)
    snap = rt1.start_run("officeval_060")
    rid = snap["run_id"]
    assert (runs_root / rid / "run_state.json").is_file()

    # Create a legacy completed directory (with delivery/PPT.pptx) and an aborted one (no delivery)
    legacy_ok = runs_root / "ovlive-legacyok01"
    (legacy_ok / "delivery").mkdir(parents=True)
    (legacy_ok / "delivery" / "PPT.pptx").write_bytes(b"placeholder")
    legacy_empty = runs_root / "ovlive-legacyno02"
    (legacy_empty / "worker_A").mkdir(parents=True)

    # Simulate backend restart
    rt2 = OfficeValLiveRuntime(runs_root=runs_root)
    loaded_ids = {r["run_id"] for r in rt2.list_runs()}
    assert rid in loaded_ids
    assert "ovlive-legacyok01" in loaded_ids
    assert "ovlive-legacyno02" not in loaded_ids

    reloaded = rt2.get_run(rid)
    assert reloaded is not None
    assert reloaded["status"] == "stopped"

    recovered = rt2.get_run("ovlive-legacyok01")
    assert recovered is not None
    assert recovered["status"] == "completed"
    assert recovered["task_id"] == "officeval_060"
    assert (legacy_ok / "run_state.json").is_file()
