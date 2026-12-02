"""Validate the frozen Demo2 three-route experiment manifest."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "scripts" / "experiments" / "demo2_three_route_manifest-20261116.json"
EXPECTED_ROUTES = {"single_controller", "fixed_workflow", "bounded_delegate"}
EXPECTED_EXECUTION_MODES = {"provider_readonly", "route_gate_only", "fault_injection_readonly"}
EXPECTED_FAMILIES = {
    "single_item",
    "disjoint_sources",
    "same_source_pseudo_parallel",
    "strong_dependency",
    "branch_summary",
    "human_gate",
    "side_effect_intent",
    "missing_source_ambiguity",
    "local_worker_failure",
}


def validate(data: dict[str, object]) -> list[str]:
    errors: list[str] = []
    if data.get("manifest_id") != "demo2-three-route-v1-20261116":
        errors.append("manifest_id is not frozen to v1")
    if set(data.get("routes", [])) != EXPECTED_ROUTES:
        errors.append("routes must contain the three declared execution routes")
    controls = data.get("shared_controls")
    if not isinstance(controls, dict) or controls.get("repeats_per_family") != 5:
        errors.append("shared_controls.repeats_per_family must be 5")
    if not isinstance(controls, dict) or controls.get("raw_provider_text_saved") is not False:
        errors.append("raw provider text must not be saved")
    families = data.get("task_families")
    if not isinstance(families, list):
        return ["task_families must be a list"]
    ids = {item.get("id") for item in families if isinstance(item, dict)}
    if ids != EXPECTED_FAMILIES:
        errors.append(f"task family ids differ: {sorted(ids)}")
    if len(families) != 9:
        errors.append("exactly 9 task families are required")
    for item in families:
        if not isinstance(item, dict):
            errors.append("task family must be an object")
            continue
        family_id = item.get("id", "<missing>")
        if not item.get("label") or not item.get("description"):
            errors.append(f"{family_id}: label and description are required")
        if item.get("execution_mode") not in EXPECTED_EXECUTION_MODES:
            errors.append(f"{family_id}: unsupported execution_mode")
        if not isinstance(item.get("source_refs"), list) or not item["source_refs"]:
            errors.append(f"{family_id}: source_refs must be non-empty")
        if not item.get("instruction"):
            errors.append(f"{family_id}: instruction is required")
        if item.get("preferred_route") not in EXPECTED_ROUTES:
            errors.append(f"{family_id}: preferred_route is invalid")
        if not isinstance(item.get("route_reason_codes"), list) or not item["route_reason_codes"]:
            errors.append(f"{family_id}: route_reason_codes must be non-empty")
        profile = item.get("quality_profile")
        if not isinstance(profile, dict) or not profile.get("kind"):
            errors.append(f"{family_id}: quality_profile.kind is required")
        if item.get("execution_mode") == "route_gate_only" and item.get("preferred_route") == "bounded_delegate":
            errors.append(f"{family_id}: route_gate_only cannot prefer bounded_delegate")
    return errors


def main() -> int:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    errors = validate(data)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(json.dumps({
        "manifest_id": data["manifest_id"],
        "task_families": len(data["task_families"]),
        "repeats_per_family": data["shared_controls"]["repeats_per_family"],
        "routes": data["routes"],
        "status": "valid",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
