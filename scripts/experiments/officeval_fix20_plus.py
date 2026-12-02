"""FIX20-02 additive selector layered on the frozen V gate."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from scripts.experiments.officeval_fix20_select import _inventory, _read_file


CHART_AUDIT_TASKS = {"officeval_089", "officeval_097", "officeval_099"}
NEGATIVE_OR_UNCERTAIN = re.compile(
    r"不|非|未|勿|不要|无需|不必|禁止|避免|示例|例如|比如|可选|任选|建议|或者|或|\b(?:not|don't|do not|example|optional|or|instead)\b",
    re.I,
)
QUOTE = r'["“「]([^"”」\n]{1,120})["”」]'


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _id(task: Any) -> str | None:
    if isinstance(task, str):
        return task
    if isinstance(task, dict):
        value = task.get("id", task.get("task_id"))
        return str(value) if value else None
    return None


def _source_root(task: Any, contract: Any) -> Path | None:
    for obj in (task, contract):
        if isinstance(obj, dict):
            for key in ("source_dir", "raw_files_dir", "input_dir"):
                value = obj.get(key)
                if isinstance(value, (str, Path)):
                    p = Path(value)
                    if p.is_dir():
                        return p
    task_id = _id(task)
    if task_id:
        repo = Path(__file__).resolve().parents[2]
        p = repo / "outputs" / "ov-full-data" / "task_files" / task_id
        if p.is_dir():
            return p
    return None


def _expected_input_hash(task: Any, contract: Any, filename: str) -> str | None:
    for obj in (task, contract):
        if not isinstance(obj, dict):
            continue
        for field in ("inputs", "source_hashes", "input_hashes"):
            values = obj.get(field)
            if isinstance(values, dict) and isinstance(values.get(filename), str):
                return values[filename].lower()
    return None


def _chart_observations(task: Any, instruction: str, contract: Any,
                        base: Path, candidate: Path) -> dict[str, Any]:
    units = contract.get("units", []) if isinstance(contract, dict) else []
    result: dict[str, Any] = {"applicable": False, "coverage": "unknown", "reason": "", "checks": [],
                              "source_protection": {"state": "unknown"}}
    task_id = _id(task)
    if task_id not in CHART_AUDIT_TASKS:
        result["coverage"] = "not_applicable"
        result["reason"] = "outside frozen CS chart-audit scope"
        return result
    if len(units) != 1:
        result["reason"] = "chart audit requires one contracted workbook"
        return result
    filename = units[0].get("name")
    if not isinstance(filename, str) or Path(filename).suffix.lower() != ".xlsx":
        result["reason"] = "contract does not identify one XLSX deliverable"
        return result
    src_root = _source_root(task, contract)
    src = src_root / filename if src_root else None
    base_file, candidate_file = base / filename, candidate / filename
    if not src or not src.is_file() or src.is_symlink() or not candidate_file.is_file():
        result["reason"] = "frozen source or candidate workbook unavailable"
        return result

    result["applicable"] = True
    source_hash_before = _sha256(src)
    expected = _expected_input_hash(task, contract, filename)
    if expected and source_hash_before != expected:
        result["source_protection"] = {"state": "fail", "reason": "source hash differs from frozen input"}
        result["coverage"] = "blocked"
        return result
    if not expected:
        result["source_protection"] = {"state": "unknown", "reason": "no frozen source hash supplied"}
        result["reason"] = "source hash unavailable; inherit V"
        return result
    try:
        # Reuse the frozen task-specific CS audits: 089 checks each metric's
        # source-bound periods/series; 097 and 099 check each question's chart,
        # placement, source pairs, and original worksheet preservation.
        if task_id == "officeval_089":
            from scripts.experiments.officeval_cs_audit import verify
        else:
            from scripts.experiments.officeval_cs_survey import verify
        before_rows = verify(task_id, src, base)
        after_rows = verify(task_id, src, candidate)
        if _sha256(src) != source_hash_before:
            result["source_protection"] = {"state": "fail", "reason": "source changed during read-only audit"}
            result["coverage"] = "blocked"
            return result
        before_by = {str(x.get("id")): x for x in before_rows}
        after_by = {str(x.get("id")): x for x in after_rows}
        if before_by.keys() != after_by.keys():
            result["reason"] = "frozen CS audit requirement identity mismatch"
            return result
        if task_id == "officeval_089":
            protected = bool(after_rows) and all(bool(x.get("protected")) for x in after_rows)
            chart_before = {k: x for k, x in before_by.items()}
            chart_after = {k: x for k, x in after_by.items()}
        else:
            source_row = after_by.get("source_region", {})
            protected = source_row.get("state") == "correct" and bool(source_row.get("protected"))
            chart_before = {k: x for k, x in before_by.items() if k != "source_region"}
            chart_after = {k: x for k, x in after_by.items() if k != "source_region"}
        result["source_protection"] = {"state": "pass" if protected else "fail",
                                       "sha256": source_hash_before,
                                       "method": "frozen_cs_source_bound_audit"}
        for rid, after_row in chart_after.items():
            before_row = chart_before[rid]
            old_state, new_state = before_row.get("state"), after_row.get("state")
            result["checks"].append({"id": rid, "state": "pass" if new_state == "correct" else str(new_state),
                                     "before": old_state, "after": new_state,
                                     "newly_satisfied": old_state != "correct" and new_state == "correct",
                                     "added_correct_native_chart": old_state != "correct" and new_state == "correct",
                                     "progress_before": before_row.get("progress"),
                                     "progress_after": after_row.get("progress"),
                                     "observed": after_row.get("observed")})
        result["coverage"] = "covered" if result["checks"] else "unknown"
    except Exception as exc:
        result["coverage"] = "unknown"
        result["reason"] = f"frozen CS chart audit unavailable: {type(exc).__name__}"
    return result


def _title_requirements(instruction: str, units: Any) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    units = units.get("units", []) if isinstance(units, dict) else units
    if not isinstance(units, list):
        units = []
    requirements: list[dict[str, Any]] = []
    unknown: list[dict[str, str]] = []
    for clause in re.split(r"[。！？；;\n]+", instruction):
        if not re.search(r"标题|小节|章节", clause):
            continue
        if NEGATIVE_OR_UNCERTAIN.search(clause):
            unknown.append({"clause": clause.strip(), "reason": "negative, optional, example or uncertain wording"})
            continue
        # Specific native PPT slide title, e.g. 将第2页标题设置为“摘要”.
        m = re.fullmatch(r"\s*(?:将|把)?(?:第\s*(\d{1,3})\s*(?:页|张)(?:幻灯片|PPT)?|首页)(?:的)?标题(?:设置为|设为|改为|定为)\s*[“\"]([^”\"]{1,120})[”\"]\s*", clause)
        if m:
            targets = [u for u in units if str(u.get("name", "")).lower().endswith(".pptx")]
            if len(targets) == 1:
                slide = int(m.group(1) or 1)
                requirements.append({"id": f"title.slide.{slide}", "target": targets[0]["name"],
                                     "kind": "pptx_slide_title", "slide": slide, "value": m.group(2)})
            else:
                unknown.append({"clause": clause.strip(), "reason": "PPTX target is not unique"})
            continue
        # A Word subheading is measurable only when both its parent section and
        # requested new heading are explicit, permitting native heading-order checks.
        m = re.fullmatch(r"\s*在\s*[“\"]([^”\"]{1,120})[”\"](?:章节|小节)?下(?:新增|添加|插入)(?:一个)?(?:小节标题|小节|章节标题)\s*[“\"]([^”\"]{1,120})[”\"]\s*", clause)
        if m:
            targets = [u for u in units if str(u.get("name", "")).lower().endswith(".docx")]
            if len(targets) == 1:
                requirements.append({"id": "heading.section." + m.group(2), "target": targets[0]["name"],
                                     "kind": "docx_subheading_after", "parent": m.group(1), "value": m.group(2)})
            else:
                unknown.append({"clause": clause.strip(), "reason": "DOCX target is not unique"})
            continue
        unknown.append({"clause": clause.strip(), "reason": "no supported explicit native title/section location"})
    return requirements, unknown


def _native_title_state(root: Path, req: dict[str, Any]) -> tuple[str, str]:
    path = root / req["target"]
    if not path.is_file() or path.is_symlink():
        return "fail", "required title file absent"
    try:
        if req["kind"] == "pptx_slide_title":
            data = _read_file(path)
            title = data.get("titles", {}).get(f"slide:{req['slide']}")
            if title is None:
                return "unknown", "native title placeholder unavailable"
            return ("pass", "native slide title matches") if title.strip() == req["value"].strip() else ("fail", "native slide title differs")
        from docx import Document
        doc = Document(path)
        headings = []
        for p in doc.paragraphs:
            name = getattr(p.style, "name", "") or ""
            match = re.search(r"Heading\s*(\d+)|标题\s*(\d+)", name, re.I)
            level = int(next(x for x in match.groups() if x)) if match else None
            if level:
                headings.append((level, p.text.strip()))
        parent = req["parent"].strip()
        child = req["value"].strip()
        for i, (level, title) in enumerate(headings):
            if title != parent:
                continue
            for next_level, next_title in headings[i + 1:]:
                if next_level <= level:
                    break
                if next_title == child:
                    return "pass", "native subheading appears under requested section"
        return "fail", "requested native subheading is not under the named section"
    except Exception as exc:
        return "unknown", f"native title parse unavailable: {type(exc).__name__}"


def _v_hard_gate(contract: Any, candidate: Path) -> tuple[bool, list[str], dict[str, Any]]:
    from scripts.experiments.officeval_fix20_select import _audit, _checks_from_contract
    units = contract.get("units", []) if isinstance(contract, dict) else contract
    checks, _ = _checks_from_contract(contract)
    expected = {str(u["name"]).casefold(): str(u["name"]) for u in units
                if isinstance(u, dict) and isinstance(u.get("name"), str)}
    audit = _audit(candidate, expected, checks)
    return bool(audit["complete"]), [], audit


def choose_plus(task: Any, instruction: str, contract: Any, base: str | Path,
                candidate: str | Path, v_decision: dict[str, Any]) -> dict[str, Any]:
    """Apply only covered FIX20-02 checks; preserve V whenever added evidence is blank."""
    base, candidate = Path(base), Path(candidate)
    v_accepted = bool(v_decision.get("accepted")) if isinstance(v_decision, dict) else False
    unit_seq = contract.get("units", []) if isinstance(contract, dict) else contract
    if not isinstance(unit_seq, list):
        unit_seq = []
    expected = {str(u.get("name", "")).casefold() for u in unit_seq if isinstance(u, dict) and u.get("name")}
    base_files, _ = _inventory(base)
    candidate_files, collisions = _inventory(candidate)
    inventory_complete = bool(expected) and set(candidate_files) == expected and not collisions
    hard_complete, _, v_audit = _v_hard_gate(contract, candidate)
    complete = inventory_complete and hard_complete
    reasons: list[str] = []
    if not complete:
        reasons.append("V_hard_delivery_gate_failed")

    chart = _chart_observations(task, instruction, contract, base, candidate)
    title_reqs, title_unknown = _title_requirements(instruction, unit_seq)
    title_checks = []
    for req in title_reqs:
        bstate, bdetail = _native_title_state(base, req)
        cstate, cdetail = _native_title_state(candidate, req)
        title_checks.append({"id": req["id"], "before": bstate, "after": cstate,
                             "before_detail": bdetail, "after_detail": cdetail,
                             "newly_satisfied": bstate != "pass" and cstate == "pass"})

    # Existing V checks are monotonic: any explicitly supplied V regression
    # remains a hard reject, even when W has no additional coverage.
    v_check_info = v_decision.get("checks", {}) if isinstance(v_decision, dict) else {}
    v_regressed = list(v_check_info.get("regressed", [])) if isinstance(v_check_info, dict) else []
    if isinstance(v_check_info, dict):
        b_rows = {x.get("id"): x.get("status") for x in v_check_info.get("before", []) if isinstance(x, dict)}
        a_rows = {x.get("id"): x.get("status") for x in v_check_info.get("after", []) if isinstance(x, dict)}
        v_regressed.extend(k for k, state in b_rows.items() if state == "pass" and a_rows.get(k) != "pass")
    v_regressed = sorted(set(v_regressed))
    if v_regressed:
        reasons.append("V_check_regression")
    title_regressed = [x["id"] for x in title_checks if x["before"] == "pass" and x["after"] != "pass"]
    chart_regressed = [x["id"] for x in chart.get("checks", [])
                       if x.get("before") == "correct" and x.get("after") != "correct"]
    chart_source_failed = chart.get("source_protection", {}).get("state") == "fail"
    if title_regressed:
        reasons.append("native_title_regression")
    if chart_regressed or chart_source_failed:
        reasons.append("native_chart_or_source_regression")

    title_gain = any(x["newly_satisfied"] for x in title_checks)
    chart_gain = any(x.get("added_correct_native_chart") for x in chart.get("checks", []))
    title_covered = any(x["before"] != "unknown" or x["after"] != "unknown" for x in title_checks)
    chart_covered = chart.get("coverage") == "covered" and any(
        x.get("after") != "unknown" for x in chart.get("checks", []))
    added_gate = title_covered or chart_covered
    evidence_empty = not added_gate
    if evidence_empty:
        inherited = v_accepted and complete
        accepted = inherited and not reasons
    else:
        inherited = complete
        accepted = complete and not reasons and (title_gain or chart_gain)
    if not evidence_empty and not (title_gain or chart_gain):
        reasons.append("no_new_correct_supported_requirement")
        accepted = False
    gate_changes = {
        "v_gate_accepted": v_accepted,
        "v_hard_delivery_gate": "pass" if complete else "fail",
        "v_hard_check_audit": v_audit,
        "w_added_gate": added_gate,
        "w_gate_coverage": "inherited_v" if evidence_empty else "covered",
        "w_newly_satisfied_titles": [x["id"] for x in title_checks if x["newly_satisfied"]],
        "w_chart_gains": [x["id"] for x in chart.get("checks", []) if x.get("added_correct_native_chart")],
        "v_regressions": v_regressed,
        "w_regressions": title_regressed + chart_regressed,
    }
    return {"accepted": bool(accepted), "gate_changes": gate_changes,
            "coverage": {"contract_files": "complete" if complete else "incomplete",
                         "chart_audit": chart.get("coverage"),
                         "title_constraints": "covered" if title_covered else "unknown_or_absent"},
            "checks": {"titles": title_checks, "charts": chart.get("checks", []),
                       "chart_source_protection": chart.get("source_protection"),
                       "base_inventory": sorted(base_files), "candidate_inventory": sorted(candidate_files),
                       "unexpected_or_missing_files": sorted(set(base_files) ^ set(candidate_files)) if not complete else []},
            "unknown": {"chart": chart.get("reason", ""), "title_constraints": title_unknown,
                       "visual_or_semantic_quality": "not evaluated; preserve V only"},
            "reasons": reasons}
