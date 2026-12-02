"""Unit tests for D-CERA OfficeVal harness & v4.1-flash model configuration."""

from __future__ import annotations

import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

from services.api.app.application.collaboration_review import (
    DependencyAssessment,
    evaluate_monotonic_contribution_adoption,
    worker_duty,
)
from services.api.app.application.harness_runtime import (
    OpenAICompatibleHarnessAnalyst,
    OpenAICompatibleHarnessPlanner,
)

REPO = Path(__file__).resolve().parents[2]
EXP = REPO / "scripts/experiments"
if str(EXP) not in sys.path:
    sys.path.insert(0, str(EXP))

from officeval_dcera.agents import evaluate_monotonic_gate, route_task  # noqa: E402
from officeval_dcera.cmav import extract_pairwise_probe_json, pick_pairwise_winner  # noqa: E402
from officeval_dcera.routing import (  # noqa: E402
    compute_post_draft_risk,
    compute_task_complexity_profile,
    decide_post_escalation,
    decide_pre_topology,
)
from officeval_dcera.sandbox import (  # noqa: E402
    compute_ooxml_fingerprint,
    compute_structural_diff,
    extract_probe_json,
    validate_ooxml_integrity,
)


def _write_zip(path: Path, members: dict[str, bytes]) -> Path:
    with ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def test_ooxml_integrity_catches_dangling_relationship(tmp_path: Path) -> None:
    good = _write_zip(
        tmp_path / "good.pptx",
        {
            "ppt/presentation.xml": b'<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>',
            "ppt/slides/slide1.xml": (
                b'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                b'<a:blip r:embed="rId1" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/></p:sld>'
            ),
            "ppt/slides/_rels/slide1.xml.rels": (
                b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                b'<Relationship Id="rId1" Target="../media/image1.png"/></Relationships>'
            ),
        },
    )
    ok, issues = validate_ooxml_integrity(good)
    assert ok is True
    assert issues == []

    broken = _write_zip(
        tmp_path / "broken.pptx",
        {
            "ppt/presentation.xml": b'<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"/>',
            "ppt/slides/slide1.xml": (
                b'<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                b'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                b'<a:blip r:embed="rId99" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/></p:sld>'
            ),
            "ppt/slides/_rels/slide1.xml.rels": (
                b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
            ),
        },
    )
    ok2, issues2 = validate_ooxml_integrity(broken)
    assert ok2 is False
    assert any("dangling_rel:ppt/slides/slide1.xml:rId99" in item for item in issues2)


def test_ooxml_integrity_supports_xlsm_and_pdf(tmp_path: Path) -> None:
    xlsm = _write_zip(
        tmp_path / "macro.xlsm",
        {"xl/workbook.xml": b'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"/>'},
    )
    assert validate_ooxml_integrity(xlsm) == (True, [])

    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\n")
    assert validate_ooxml_integrity(pdf) == (True, [])


def test_monotonic_gate_blocks_preservation_regression() -> None:
    draft = {
        "checks": [
            {"id": "c_transition", "kind": "preservation", "status": "PASS"},
            {"id": "c_title", "kind": "target", "status": "FAIL"},
        ]
    }
    # Fixes title, but breaks existing transition (exact 067 failure mode!)
    regressed = {
        "checks": [
            {"id": "c_transition", "kind": "preservation", "status": "REGRESSION"},
            {"id": "c_title", "kind": "target", "status": "PASS"},
        ]
    }
    decision = evaluate_monotonic_gate(
        draft_probe=draft,
        refined_probe=regressed,
        refined_files={"a.pptx": "abc"},
        refined_integrity_issues={},
    )
    assert decision.adopted_refined is False
    assert decision.regressions == ["c_transition"]

    # Fixes title AND preserves transition -> strict monotonic adoption
    improved = {
        "checks": [
            {"id": "c_transition", "kind": "preservation", "status": "PASS"},
            {"id": "c_title", "kind": "target", "status": "PASS"},
        ]
    }
    decision_ok = evaluate_monotonic_gate(
        draft_probe=draft,
        refined_probe=improved,
        refined_files={"a.pptx": "def"},
        refined_integrity_issues={},
    )
    assert decision_ok.adopted_refined is True

    # Bilateral arbitration: disputed false positive does not block adoption of verified accepted fix
    draft_fp = {
        "checks": [
            {"id": "c_false_pos", "kind": "preservation", "status": "REGRESSION"},
            {"id": "c_real_bug", "kind": "target", "status": "FAIL"},
            {"id": "c_keep", "kind": "preservation", "status": "PASS"},
        ]
    }
    refined_fp = {
        "checks": [
            {"id": "c_false_pos", "kind": "preservation", "status": "REGRESSION"},
            {"id": "c_real_bug", "kind": "target", "status": "PASS"},
            {"id": "c_keep", "kind": "preservation", "status": "PASS"},
        ]
    }
    decision_arb = evaluate_monotonic_gate(
        draft_probe=draft_fp,
        refined_probe=refined_fp,
        refined_files={"a.xlsx": "ghi"},
        refined_integrity_issues={},
        accepted_ids=["c_real_bug"],
        disputed_ids=["c_false_pos"],
    )
    assert decision_arb.adopted_refined is True
    assert decision_arb.disputed_ids == ["c_false_pos"]


def test_extract_probe_json_and_router(tmp_path: Path) -> None:
    out = 'some debug log\nPROBE_JSON_START\n{"checks": [{"id": "c1", "status": "PASS"}]}\nPROBE_JSON_END\n'
    parsed = extract_probe_json(out)
    assert parsed == {"checks": [{"id": "c1", "status": "PASS"}]}

    (tmp_path / "sheet.xlsx").write_bytes(b"x")
    r_simple = route_task("在 Sheet2 添加图表", tmp_path)
    assert r_simple.use_grounding_specialist is False
    assert r_simple.use_blind_auditor is True

    (tmp_path / "ref.png").write_bytes(b"png")
    r_multi = route_task("参考图片修改表格", tmp_path)
    assert r_multi.use_grounding_specialist is True


def test_harness_accepts_v41_flash_and_pro_but_rejects_unknown() -> None:
    for m in ("deepseek-v4.1-flash", "deepseek-v4-pro"):
        p = OpenAICompatibleHarnessPlanner(base_url="https://example.invalid/v1", api_key="k", model=m)
        a = OpenAICompatibleHarnessAnalyst(base_url="https://example.invalid/v1", api_key="k", model=m)
        assert p.model == m and a.model == m

    with pytest.raises(ValueError):
        OpenAICompatibleHarnessPlanner(base_url="https://example.invalid/v1", api_key="k", model="unknown-model")


def test_cmav_pairwise_probe_and_winner_selection() -> None:
    out = 'log\nPAIR_JSON_START\n{"A": {"pass": 6, "fail": 2}, "B": {"pass": 9, "fail": 0}, "winner": "B"}\nPAIR_JSON_END\n'
    parsed = extract_pairwise_probe_json(out)
    assert parsed is not None
    w, reason = pick_pairwise_winner(
        a_files={"x.xlsx": "1"},
        b_files={"x.xlsx": "2"},
        a_integrity={},
        b_integrity={},
        probe_json=parsed,
        llm_judgment=None,
    )
    assert w == "B"
    assert "probe_verified_B_wins" in reason

    # OOXML integrity overrides probe if B is corrupted
    w2, reason2 = pick_pairwise_winner(
        a_files={"x.pptx": "1"},
        b_files={"x.pptx": "2"},
        a_integrity={},
        b_integrity={"x.pptx": ["dangling_rel"]},
        probe_json=parsed,
        llm_judgment=None,
    )
    assert w2 == "A"
    assert reason2 == "only_A_ooxml_valid"


def test_demo2_cmav_collaboration_duty_and_monotonic_adoption() -> None:
    assert "C-MAV Wave 1" in worker_duty(0)
    assert "双契约互斥" in worker_duty(1)
    assert "Pairwise Cross-Review" in worker_duty(2)

    ok_assessment = DependencyAssessment(
        contribution_id="c-1",
        verdict="supported",
        explanation="原文一致",
        finding_ids=("f-1",),
    )
    conflict_assessment = DependencyAssessment(
        contribution_id="c-2",
        verdict="conflict",
        explanation="数值不一致",
        finding_ids=("f-2",),
    )
    adopted = evaluate_monotonic_contribution_adoption(
        parent_verified_refs={"ref-a"},
        candidate_verified_refs={"ref-a", "ref-b"},
        assessments=(ok_assessment,),
    )
    assert adopted.adopt_candidate is True
    assert adopted.preserved_parent_refs == ("ref-a",)

    blocked = evaluate_monotonic_contribution_adoption(
        parent_verified_refs={"ref-a"},
        candidate_verified_refs={"ref-a", "ref-b"},
        assessments=(ok_assessment, conflict_assessment),
    )
    assert blocked.adopt_candidate is False
    assert blocked.conflict_count == 1


def test_structural_diff_detects_formula_and_macro_loss(tmp_path: Path) -> None:
    in_dir = tmp_path / "in"
    out_dir = tmp_path / "out"
    in_dir.mkdir()
    out_dir.mkdir()

    sheet_with_formulas = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        b'<row r="1"><c r="A1"><f>SUM(B1:B5)</f></c><c r="A2"><f>SUM(C1:C5)</f></c>'
        b'<c r="A3"><f>AVERAGE(D1:D5)</f></c><c r="A4"><f>MAX(E1:E5)</f></c></row>'
        b'</sheetData></worksheet>'
    )
    sheet_no_formulas = (
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        b'<row r="1"><c r="A1"><v>10</v></c></row></sheetData></worksheet>'
    )
    wb_xml = b'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="S1" sheetId="1"/></sheets></workbook>'

    _write_zip(in_dir / "report.xlsm", {"xl/workbook.xml": wb_xml, "xl/worksheets/sheet1.xml": sheet_with_formulas, "xl/vbaProject.bin": b"VBA"})
    _write_zip(out_dir / "report.xlsm", {"xl/workbook.xml": wb_xml, "xl/worksheets/sheet1.xml": sheet_no_formulas})

    fp = compute_ooxml_fingerprint(in_dir / "report.xlsm")
    assert fp["formula_count"] == 4
    assert fp["has_vba"] is True

    diff = compute_structural_diff(in_dir, out_dir)
    assert any("formula_drop:report.xlsm:4->0" in a for a in diff["alarms"])
    assert any("macro_dropped:report.xlsm" in a for a in diff["alarms"])

    # Alarm tiebreaker selects candidate with fewer preservation alarms when probe is tied
    w, reason = pick_pairwise_winner(
        a_files={"report.xlsm": "1"},
        b_files={"report.xlsm": "2"},
        a_integrity={},
        b_integrity={},
        probe_json={"A": {"pass": 3, "fail": 1}, "B": {"pass": 3, "fail": 1}},
        llm_judgment=None,
        a_alarms=[],
        b_alarms=diff["alarms"],
    )
    assert w == "A"
    assert "preservation_alarm_tiebreak" in reason


def test_adaptive_single_vs_multi_gating_signals(tmp_path: Path) -> None:
    simple_in = tmp_path / "simple_in"
    simple_out = tmp_path / "simple_out"
    simple_in.mkdir()
    simple_out.mkdir()
    wb_xml = b'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="S1" sheetId="1"/></sheets></workbook>'
    _write_zip(simple_in / "a.xlsx", {"xl/workbook.xml": wb_xml})
    _write_zip(simple_out / "a.xlsx", {"xl/workbook.xml": wb_xml})

    prof_simple = compute_task_complexity_profile("把第一列排序", simple_in)
    assert prof_simple.c_pre < 0.30
    assert decide_pre_topology(prof_simple, pre_threshold=0.60).mode == "single_probe_first"

    # Clean fast completion stays on single fast-path
    risk_clean = compute_post_draft_risk(
        profile=prof_simple,
        input_dir=simple_in,
        cand_dir=simple_out,
        out_files={"a.xlsx": "hash"},
        integrity={},
        done_flag=True,
        calls_used=3,
        max_worker_calls=8,
    )
    assert decide_post_escalation(prof_simple, risk_clean, post_threshold=0.35).mode == "single_fast_path"

    # Exhausted budget without done=True triggers escalation to Multi-Agent C-MAV
    risk_struggle = compute_post_draft_risk(
        profile=prof_simple,
        input_dir=simple_in,
        cand_dir=simple_out,
        out_files={"a.xlsx": "hash"},
        integrity={},
        done_flag=False,
        calls_used=8,
        max_worker_calls=8,
    )
    assert decide_post_escalation(prof_simple, risk_struggle, post_threshold=0.35).mode == "escalated_cmav"
