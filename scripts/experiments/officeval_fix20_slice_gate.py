"""Prepare the FIX20-04b scoped slice gate; never calls a model or grader."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from lxml import etree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import officeval_fix20_local_office as frozen_office
import officeval_fix20_local_run as base_run

OUT = ROOT / "outputs/officeval-fix20-04b-20261125"
PROTOCOL = ROOT / "docs/evidence/DEMO2-FIX20-04B-PROTOCOL.md"
BASE_OUT = ROOT / "outputs/officeval-fix20-04-20261125"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
PNS = f"{{{P}}}"
TRANSITION_ID = "pptx.slide.transitions"
TARGET_TASK = "officeval_067"
TARGET_FILE = "智慧园区再生水管网.pptx"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canonical(node: ET._Element) -> bytes:
    return ET.tostring(node, method="c14n", exclusive=False, with_comments=True)


def _transition_bytes(root: ET._Element) -> bytes | None:
    nodes = root.findall(PNS + "transition")
    if not nodes:
        return None
    if len(nodes) != 1:
        return b"AMBIGUOUS_MULTIPLE_TRANSITIONS"
    return canonical(nodes[0])


def _partition(archive: zipfile.ZipFile) -> dict:
    ordered = frozen_office._pptx_roots(archive)
    states = [frozen_office._slide_transition(root) for _, root in ordered]
    signatures = [sig for _, sig in states]
    endpoint_ok = (len(ordered) >= 2 and states[0][0] == "met" and states[-1][0] == "met"
                   and signatures[0] == signatures[-1])
    seen = {signatures[0]} if endpoint_ok else set()
    missing: list[int] = []
    unknown: list[int] = []
    duplicates: list[int] = []
    correct: list[int] = []
    for i, (state, signature) in enumerate(states):
        position = i + 1
        if state == "unknown":
            unknown.append(position)
        elif state == "missing":
            missing.append(position)
        elif i in {0, len(states) - 1}:
            if endpoint_ok:
                correct.append(position)
        elif signature in seen:
            duplicates.append(position)
        else:
            seen.add(signature)
            correct.append(position)
    return {
        "slide_names": [name for name, _ in ordered],
        "states": [state for state, _ in states],
        "signatures": signatures,
        "endpoint_ok": endpoint_ok,
        "missing_positions": missing,
        "unknown_positions": unknown,
        "duplicate_positions": duplicates,
        "correct_positions": correct,
        "known_violations": sorted(set(missing + duplicates)),
    }


def assess_slice(source: Path, candidate: Path) -> dict:
    """Admit only a strict known-gap reduction with all other facts preserved."""
    source, candidate = Path(source), Path(candidate)
    receipt = {"accepted": False, "reasons": []}
    try:
        with zipfile.ZipFile(source) as before_zip, zipfile.ZipFile(candidate) as after_zip:
            before = _partition(before_zip)
            after = _partition(after_zip)
            receipt["before"] = before
            receipt["after"] = after
            if not before["endpoint_ok"] or not after["endpoint_ok"]:
                receipt["reasons"].append("endpoints_not_proven_equal")
            if not before["known_violations"]:
                receipt["reasons"].append("no_identified_known_gap")
            if not set(after["known_violations"]) < set(before["known_violations"]):
                receipt["reasons"].append("known_gap_set_did_not_strictly_shrink")
            if not set(after["missing_positions"]) <= set(before["missing_positions"]):
                receipt["reasons"].append("new_missing_position")
            if set(after["unknown_positions"]) != set(before["unknown_positions"]):
                receipt["reasons"].append("unknown_position_set_changed")
            if before_zip.namelist() != after_zip.namelist():
                receipt["reasons"].append("zip_member_inventory_changed")
            if set(before["slide_names"]) != set(after["slide_names"]):
                receipt["reasons"].append("slide_part_inventory_changed")
            changed_members = [name for name in before_zip.namelist()
                               if name in after_zip.namelist()
                               and before_zip.read(name) != after_zip.read(name)]
            receipt["changed_members"] = changed_members
            allowed_slides = {before["slide_names"][i - 1] for i in before["known_violations"]}
            changed_slides = set(changed_members) & set(before["slide_names"])
            if not changed_members or not changed_slides <= allowed_slides:
                receipt["reasons"].append("changed_part_outside_identified_positions")
            if any(name not in before["slide_names"] for name in changed_members):
                receipt["reasons"].append("non_target_zip_member_changed")
            changed_positions = {before["slide_names"].index(name) + 1 for name in changed_slides}
            if not changed_positions <= set(before["known_violations"]):
                receipt["reasons"].append("previously_correct_or_unknown_slide_changed")
            for position in before["unknown_positions"]:
                name = before["slide_names"][position - 1]
                if before_zip.read(name) != after_zip.read(name):
                    receipt["reasons"].append(f"unknown_slide_bytes_changed:{position}")
            for position in before["correct_positions"]:
                name = before["slide_names"][position - 1]
                if before_zip.read(name) != after_zip.read(name):
                    receipt["reasons"].append(f"previously_correct_slide_changed:{position}")
            for name in changed_slides:
                old_root = ET.fromstring(before_zip.read(name))
                new_root = ET.fromstring(after_zip.read(name))
                old_transition = _transition_bytes(old_root)
                new_transition = _transition_bytes(new_root)
                for root in (old_root, new_root):
                    for transition in root.findall(PNS + "transition"):
                        root.remove(transition)
                if canonical(old_root) != canonical(new_root):
                    receipt["reasons"].append(f"non_transition_xml_changed:{name}")
                position = before["slide_names"].index(name) + 1
                if position in after["known_violations"] or after["states"][position - 1] != "met":
                    receipt["reasons"].append(f"changed_position_not_explicitly_met:{position}")
                if old_transition == new_transition:
                    receipt["reasons"].append(f"transition_not_changed:{position}")
    except (OSError, KeyError, zipfile.BadZipFile, ET.XMLSyntaxError, ValueError) as exc:
        receipt["reasons"].append(f"inspection_error:{type(exc).__name__}")
    receipt["accepted"] = not receipt["reasons"]
    return receipt


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def prepare() -> None:
    if OUT.exists():
        raise FileExistsError(f"04b output already exists: {OUT}")
    frozen_path = BASE_OUT / "freeze.json"
    panel = _read(frozen_path)
    if panel["methods"].get("officeval_fix20_local_office.py") != sha(HERE / "officeval_fix20_local_office.py"):
        raise ValueError("FIX20-04 frozen local adapter hash mismatch")
    if TARGET_TASK not in panel["tasks"]:
        raise ValueError("target is outside the frozen panel")
    base_manifest = _read(BASE_OUT / "manifest.json")
    if base_manifest.get("freeze_sha256") != sha(frozen_path) or base_manifest.get("tasks") != panel["tasks"]:
        raise ValueError("FIX20-04 manifest does not bind the frozen panel")

    a_results = {}
    for task in panel["tasks"]:
        packet_path = base_run.prev.OUT / "packets" / f"{task}.json"
        packet = _read(packet_path)
        if sha(packet_path) != panel["cases"][task]["packet_sha256"]:
            raise ValueError(f"FIX20-04 packet hash mismatch: {task}")
        if base_run.prev.digest_files(base_run.prev.CS04 / task / "delivery") != packet["starting_C_files"]:
            raise ValueError(f"FIX20-04 starting seed mismatch: {task}")
        if base_run.prev.digest_files(base_run.prev.DATA / "task_files" / task) != packet["input_files"]:
            raise ValueError(f"FIX20-04 source input mismatch: {task}")
        result_path = BASE_OUT / "A/tasks" / task / "result.json"
        result = _read(result_path)
        if result.get("freeze_sha256") != sha(frozen_path):
            raise ValueError(f"A result is not bound to the frozen 04 panel: {task}")
        delivery = BASE_OUT / "A/tasks" / task / "delivery"
        actual = base_run.prev.digest_files(delivery)
        if actual != result.get("files", {}):
            raise ValueError(f"A delivery differs from its receipt: {task}")
        a_results[task] = {"path": str(result_path.relative_to(ROOT)), "sha256": sha(result_path),
                           "status": result["status"], "files": actual,
                           "failure_category": result.get("failure_category")}

    target_case = panel["cases"][TARGET_TASK]
    target_rows = [row for row in target_case["rows"] if row["target"] == TARGET_FILE
                   and row["id"] == TRANSITION_ID and row["state"] == "missing"]
    target_a = _read(BASE_OUT / "A/tasks" / TARGET_TASK / "result.json")
    if len(target_rows) != 1 or target_a.get("candidate_available") or target_a.get("files"):
        raise ValueError("frozen A target is not the preregistered rejected PPT transition case")
    if target_a.get("status") != "failed" or target_a.get("failure_category") != "local_guard_no_verified_progress":
        raise ValueError("the expected global A rejection receipt changed")

    policy = {
        "experiment": "FIX20-04b",
        "panel": panel["tasks"],
        "base": "FIX20-04 A route and exact B seed; only A-rejected explicit PPT transition task may differ",
        "target": {"task": TARGET_TASK, "file": TARGET_FILE, "requirement_id": TRANSITION_ID,
                   "selected_id_keys": [target_rows[0]["key"]], "selected_ids": [TRANSITION_ID],
                   "A_result_sha256": sha(
                       BASE_OUT / "A/tasks" / TARGET_TASK / "result.json")},
        "whole_requirement_gate": "accept only if frozen local adapter verify passes and inspect is met",
        "slice_gate": [
            "endpoints have known explicit equal transition signatures",
            "known missing/repeated position set strictly shrinks",
            "no new missing or unknown positions; unknown positions remain byte-identical",
            "all source-correct slides remain byte-identical",
            "only source-violating slide transition XML may change",
            "changed slide canonical XML excluding p:transition must match",
            "all non-slide ZIP members and slide/member inventories are identical",
            "only one exact replay of frozen A apply, same source and selected ID; no model",
        ],
        "unknown_is_not_correct": True,
        "grading": "not run by prepare; score only the unique admitted candidate using the designated scorer after explicit go-ahead",
    }
    dump(OUT / "policy-decisions.json", policy)
    dump(OUT / "manifest.json", {
        "experiment": "FIX20-04b",
        "tasks": panel["tasks"],
        "fixed_04_freeze_sha256": sha(frozen_path),
        "policy_sha256": sha(OUT / "policy-decisions.json"),
        "protocol_sha256": sha(PROTOCOL),
        "method_sha256": sha(Path(__file__)),
        "target_task": TARGET_TASK,
    })

    routes = {task: {"route": "A", "A_result": a_results[task]} for task in panel["tasks"]}
    instruction = base_run.prev.read(base_run.prev.OUT / "packets" / f"{TARGET_TASK}.json")["instruction"]
    unit = next(u for u in base_run.prev.read(base_run.prev.OUT / "packets" / f"{TARGET_TASK}.json")["units"]
                if u["name"] == TARGET_FILE)
    src = base_run.origin(TARGET_TASK, unit)
    if src is None or not src.is_file():
        raise FileNotFoundError("frozen target source is absent")
    source_hash = sha(src)
    proposal = OUT / "proposals" / TARGET_TASK / TARGET_FILE
    changed = frozen_office.apply(instruction, src, proposal, [TRANSITION_ID])
    if changed != [TRANSITION_ID] or not proposal.is_file():
        raise ValueError("frozen A apply did not produce the expected deterministic proposal")

    original_gate = frozen_office.verify(instruction, src, proposal, [TRANSITION_ID])
    whole_inspection = frozen_office.inspect(instruction, proposal)
    slice_receipt = assess_slice(src, proposal)
    routes[TARGET_TASK] = {
        "route": "slice_candidate" if slice_receipt["accepted"] else "A",
        "A_result": a_results[TARGET_TASK],
        "proposal_sha256": sha(proposal),
        "source_sha256": source_hash,
        "same_apply_changed_ids": changed,
        "whole_requirement_gate": {"accepted": original_gate, "inspection": whole_inspection},
        "slice_gate": slice_receipt,
    }
    if slice_receipt["accepted"]:
        delivery = OUT / "slice" / "tasks" / TARGET_TASK / "delivery"
        delivery.mkdir(parents=True, exist_ok=False)
        shutil.copyfile(proposal, delivery / TARGET_FILE)
        routes[TARGET_TASK]["slice_candidate_files"] = {TARGET_FILE: sha(delivery / TARGET_FILE)}
        dump(OUT / "slice" / "tasks" / TARGET_TASK / "result.json", {
            "task_id": TARGET_TASK, "arm": "slice", "status": "submitted",
            "files": routes[TARGET_TASK]["slice_candidate_files"], "selected": [TRANSITION_ID],
            "source_sha256": source_hash, "proposal_sha256": sha(proposal),
        })
    else:
        routes[TARGET_TASK]["slice_candidate_files"] = {}

    dump(OUT / "route-decisions.json", routes)
    dump(OUT / "selection-freeze.json", {
        "experiment": "FIX20-04b", "tasks": panel["tasks"],
        "policy_sha256": sha(OUT / "policy-decisions.json"),
        "manifest_sha256": sha(OUT / "manifest.json"),
        "route_decisions_sha256": sha(OUT / "route-decisions.json"),
        "protocol_sha256": sha(PROTOCOL),
        "method_sha256": sha(Path(__file__)),
        "frozen_local_adapter_sha256": sha(HERE / "officeval_fix20_local_office.py"),
        "target_source_sha256": source_hash,
        "proposal_sha256": sha(proposal),
        "candidate_sha256": (sha(OUT / "slice/tasks" / TARGET_TASK / "delivery" / TARGET_FILE)
                             if routes[TARGET_TASK]["slice_candidate_files"] else None),
        "selection_precedes_grading": True,
        "grading_started": False,
    })
    print(json.dumps({"target": TARGET_TASK, "whole_gate_accepted": original_gate,
                      "slice_gate_accepted": slice_receipt["accepted"],
                      "unknown_positions": slice_receipt.get("before", {}).get("unknown_positions"),
                      "candidate": routes[TARGET_TASK]["slice_candidate_files"]}, ensure_ascii=False, indent=2))


def grade() -> None:
    scorer_python = ROOT / "outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe"
    if Path(sys.executable).resolve() != scorer_python.resolve():
        raise RuntimeError(f"run with the designated scorer interpreter: {scorer_python}")
    freeze_path = OUT / "selection-freeze.json"
    frozen = _read(freeze_path)
    if frozen.get("experiment") != "FIX20-04b" or frozen.get("selection_precedes_grading") is not True:
        raise ValueError("04b selection freeze is absent or invalid")
    if frozen.get("method_sha256") != sha(Path(__file__)) or frozen.get("protocol_sha256") != sha(PROTOCOL):
        raise ValueError("04b method or protocol changed after candidate freeze")
    if frozen.get("frozen_local_adapter_sha256") != sha(HERE / "officeval_fix20_local_office.py"):
        raise ValueError("frozen FIX20-04 local adapter changed")
    target_receipt = _read(OUT / "route-decisions.json")[TARGET_TASK]
    if target_receipt.get("route") != "slice_candidate" or not target_receipt.get("slice_candidate_files"):
        raise ValueError("no unique admitted slice candidate is available")
    candidate_dir = OUT / "slice/tasks" / TARGET_TASK
    result = _read(candidate_dir / "result.json")
    actual = base_run.prev.digest_files(candidate_dir / "delivery")
    if actual != result.get("files") or actual != target_receipt["slice_candidate_files"]:
        raise ValueError("frozen candidate delivery bytes changed")
    if sha(candidate_dir / "delivery" / TARGET_FILE) != frozen.get("candidate_sha256"):
        raise ValueError("candidate hash differs from selection freeze")

    main_score = BASE_OUT / "formal/score-table.json"
    if not main_score.is_file():
        raise FileNotFoundError("FIX20-04 formal score table is not complete")
    main = _read(main_score)
    panel = _read(BASE_OUT / "freeze.json")["tasks"]
    rows = {row["task"]: row for row in main.get("rows", [])}
    if list(rows) != panel or len(rows) != 20 or any("A" not in row for row in rows.values()):
        raise ValueError("FIX20-04 A score panel is not the frozen 20-task order")

    sys.path.insert(0, str(HERE))
    from officeval_rg_grade import grade_new

    upstream = ROOT / "outputs/officeval-full-20261123/upstream"
    graded = grade_new(TARGET_TASK, result, candidate_dir, upstream)
    score = graded.get("normalized")
    score = None if score is None else float(score) * 100
    candidate_hash = hashlib.sha256(json.dumps(actual, sort_keys=True,
                                               separators=(",", ":")).encode()).hexdigest()
    grade_receipt = {
        "experiment": "FIX20-04b", "task": TARGET_TASK, "candidate_files": actual,
        "candidate_snapshot_sha256": candidate_hash,
        "selection_freeze_sha256": sha(freeze_path), "grader": graded,
        "scorer_python": str(Path(sys.executable).resolve()),
    }
    grade_path = OUT / "formal/candidate-grader" / f"{TARGET_TASK}.json"
    grade_path.parent.mkdir(parents=True, exist_ok=True)
    with grade_path.open("x", encoding="utf-8") as handle:
        json.dump(grade_receipt, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    table_rows = []
    for task in panel:
        a_score = rows[task]["A"]
        table_rows.append({
            "task": task,
            "route": "slice_candidate" if task == TARGET_TASK else "A",
            "A_formal_score": a_score,
            "score_source": (str(main_score.relative_to(ROOT)) if task != TARGET_TASK
                             else "FIX20-04b unique candidate grade"),
            "score": score if task == TARGET_TASK else a_score,
            "delta_vs_A": (None if task != TARGET_TASK or score is None or a_score is None
                           else score - float(a_score)),
            "candidate_sha256": actual.get(TARGET_FILE) if task == TARGET_TASK else None,
        })
    score_table = {
        "experiment": "FIX20-04b", "selection_freeze_sha256": sha(freeze_path),
        "A_baseline_source": str(main_score.relative_to(ROOT)), "unique_candidates_scored": 1,
        "score_scale": "0-100", "unknown_is_not_correct": True, "rows": table_rows,
        "scope_note": "Only 067 PPT bytes differ from A; other 19 scores link to FIX20-04 A.",
    }
    score_table_path = OUT / "formal/score-table.json"
    with score_table_path.open("x", encoding="utf-8") as handle:
        json.dump(score_table, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    report_path = ROOT / "docs/evidence/DEMO2-FIX20-04B-RESULTS-20261125.md"
    report = [
        "# FIX20-04b Supplemental Score", "",
        "Only one unique admitted candidate was graded: the scoped transition edit for officeval_067.",
        "All other rows reuse FIX20-04 formal A scores. Unknown transition pages remain unknown; the full requirement is not marked complete.", "",
        f"- Candidate score: {score if score is not None else 'NA'} / 100",
        f"- FIX20-04 A route score: {rows[TARGET_TASK]['A']} / 100",
        f"- Difference: {score - float(rows[TARGET_TASK]['A']) if score is not None and rows[TARGET_TASK]['A'] is not None else 'NA'} points",
        f"- Official verifier status: `{graded.get('official', {}).get('status', 'unknown')}`",
        "- Whole-requirement gate: rejected; slice gate: accepted; unknown slides remain unresolved.", "",
        f"Machine table: `{score_table_path.relative_to(ROOT).as_posix()}`",
    ]
    with report_path.open("x", encoding="utf-8") as handle:
        handle.write("\n".join(report) + "\n")
    print(json.dumps({"task": TARGET_TASK, "candidate_score": score,
                      "A_score": rows[TARGET_TASK]["A"], "grade_error": graded.get("grade_error")}, indent=2))


if __name__ == "__main__":
    command = sys.argv[1:] or []
    if command == ["prepare"]:
        prepare()
    elif command == ["grade"]:
        grade()
    else:
        raise SystemExit("usage: python officeval_fix20_slice_gate.py {prepare|grade}")
