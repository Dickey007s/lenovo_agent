"""C-MAV v2: Contract-Grounded Visual-Executable Multi-Agent Verification & Adaptive Escalation.

Core algorithmic mechanisms (zero task-ID hardcoding, zero official rubric leakage):
  1. Preservation-Propagation Structural Fingerprint Ledger (`compute_structural_diff`):
     Zero-LLM pre/post OOXML structural diff tracking formulas, charts, VBA macros, slide
     transitions, headers/footers, media, tables, and deliverable file coverage.
  2. Dual-Contract Independent Parallel Exploration with In-Loop Visual Self-Check:
     - Worker A (Preservation-First In-Place Editor) vs Worker B (Completeness-First Solver)
     - Both workers inspect their own rendered LibreOffice PNGs + structural preservation alarms.
  3. Epistemically-Isolated Rendered-Diff Visual + Executable Pairwise Judge:
     Mounts /input, /cand_a, /cand_b read-only; receives labeled [Original] vs [Candidate A] vs
     [Candidate B] rendered visuals AND side-by-side structural fingerprint diffs; executes ONE
     symmetric contract probe `evaluate(cand_dir)` on both candidates.
  4. Bilateral Arbitrated Surgical Polish + Monotonic Differential Replay Gate (Stage 4).
  5. Quantitative Single-vs-Multi Adaptive Gating (`run_adaptive_cmav`):
     Uses observable pre-execution ComplexityProfile C_pre in [0,1] and post-draft Risk Score
     R_post(Y_A) in [0,1] to stay on Single Fast-Path for clean low-risk tasks and escalate to
     Multi-Agent C-MAV v2 when structural/visual/preservation risk exceeds threshold.
"""

from __future__ import annotations

import concurrent.futures
import json
import re
import shutil
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .agents import (
    DUAL_CONTRACT_PROMPT,
    EXEC_TOOL,
    IMAGE_EXTS,
    ArmRunResult,
    _attach_images_content,
    _extract_tool_code,
    _render_candidate_visuals,
    _run_blind_audit_and_arbitration,
    build_sandbox_env_note,
    route_task,
)
from .llm_client import LLMConfig, MultimodalLLMClient
from .routing import (
    compute_post_draft_risk,
    compute_task_complexity_profile,
    decide_post_escalation,
    decide_pre_topology,
)
from .sandbox import (
    DEFAULT_IMAGE,
    DualCandidateSandbox,
    OfficeSandbox,
    compute_structural_diff,
    validate_ooxml_integrity,
)
from .semantic_diff import extract_deep_ooxml_semantic_diff

JUDGE_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_pairwise_judgment",
        "description": (
            "Select the superior candidate ('A' or 'B') based strictly on the executable probe evidence, "
            "structural preservation diffs, and labeled rendered visual comparisons (Original vs A vs B)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "winner": {"type": "string", "enum": ["A", "B"]},
                "a_score": {"type": "number", "description": "Estimated verified contract satisfaction ratio 0..100 for A."},
                "b_score": {"type": "number", "description": "Estimated verified contract satisfaction ratio 0..100 for B."},
                "reason": {"type": "string", "description": "Concrete factual comparison grounded in probe output, structural diff & visuals."},
            },
            "required": ["winner", "a_score", "b_score", "reason"],
        },
    },
}

STRAT_A = (
    "PRESERVATION-FIRST IN-PLACE SPECIALIST: Always load the original file(s) from /input and apply "
    "minimal, targeted in-place edits so ALL existing styles, transitions, headers, logos, live Excel formulas, "
    "macros (.xlsm), unrelated sheets/slides, and OOXML relationships remain 100% intact. Verify every C+ and C- constraint in /out."
)
STRAT_B = (
    "COMPLETENESS-FIRST INDEPENDENT SOLVER: Focus rigorously on fulfilling 100% of every requested target "
    "in C+ (exact filenames, exact target sheet/slide names, all data rows/conversions/live formulas/charts/text/borders, "
    "visual layout fidelity against reference images). Double-check every quantitative, visual, and structural detail directly against /input before saving /out."
)


def extract_pairwise_probe_json(output: str) -> dict | None:
    """Extract structured JSON comparing candidate A and B from Judge's executable probe."""
    m = re.search(r"PAIR_JSON_START\s*(\{.*?\})\s*PAIR_JSON_END", output, re.S)
    if m:
        try:
            obj = json.loads(m.group(1))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    for line in reversed(output.splitlines()):
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict) and ("A" in obj or "B" in obj or "winner" in obj):
                    return obj
            except json.JSONDecodeError:
                continue
    return None


def pick_pairwise_winner(
    *,
    a_files: dict[str, str],
    b_files: dict[str, str],
    a_integrity: dict[str, list[str]],
    b_integrity: dict[str, list[str]],
    probe_json: dict | None,
    llm_judgment: dict[str, Any] | None,
    a_alarms: list[str] | None = None,
    b_alarms: list[str] | None = None,
) -> tuple[str, str]:
    """Deterministic-first winner selection from pairwise probe + OOXML integrity + visual Judge + preservation alarms."""
    a_valid = bool(a_files) and not a_integrity
    b_valid = bool(b_files) and not b_integrity
    if a_valid and not b_valid:
        return "A", "only_A_ooxml_valid"
    if b_valid and not a_valid:
        return "B", "only_B_ooxml_valid"
    if not a_valid and not b_valid:
        if a_files and not b_files:
            return "A", "fallback_A_nonempty"
        if b_files and not a_files:
            return "B", "fallback_B_nonempty"
        return "A", "both_empty_or_invalid"

    # Both A and B are valid OOXML deliverables -> check executable probe counts first!
    if isinstance(probe_json, dict):
        a_obj = probe_json.get("A")
        b_obj = probe_json.get("B")
        if isinstance(a_obj, dict) and isinstance(b_obj, dict):
            a_pass = int(a_obj.get("pass", a_obj.get("PASS", 0)) or 0)
            b_pass = int(b_obj.get("pass", b_obj.get("PASS", 0)) or 0)
            a_fail = int(a_obj.get("fail", a_obj.get("FAIL", 0)) or 0)
            b_fail = int(b_obj.get("fail", b_obj.get("FAIL", 0)) or 0)
            a_net = a_pass - a_fail
            b_net = b_pass - b_fail
            if a_net > b_net:
                return "A", f"probe_verified_A_wins({a_pass}P/{a_fail}F vs {b_pass}P/{b_fail}F)"
            if b_net > a_net:
                return "B", f"probe_verified_B_wins({b_pass}P/{b_fail}F vs {a_pass}P/{a_fail}F)"
        w = str(probe_json.get("winner", "")).upper()
        if w in {"A", "B"}:
            return w, "probe_declared_winner"

    if isinstance(llm_judgment, dict):
        w = str(llm_judgment.get("winner", "")).upper()
        if w in {"A", "B"}:
            return w, f"judge_visual_and_probe_winner:{llm_judgment.get('reason', '')[:120]}"

    # Preservation alarm tie-breaker if probe & judge both tied/absent
    if a_alarms is not None and b_alarms is not None:
        if len(a_alarms) < len(b_alarms):
            return "A", f"preservation_alarm_tiebreak(A={len(a_alarms)}<B={len(b_alarms)})"
        if len(b_alarms) < len(a_alarms):
            return "B", f"preservation_alarm_tiebreak(B={len(b_alarms)}<A={len(a_alarms)})"

    return "A", "tie_default_A"


def _run_builder_worker(
    *,
    worker_id: str,
    strategy_directive: str,
    instruction: str,
    input_dir: Path,
    input_images: list[Path],
    grounding_card: str,
    work_dir: Path,
    cfg: LLMConfig,
    max_worker_calls: int,
    image: str,
    on_step: Callable[[dict[str, Any]], None] | None = None,
    stop_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Isolated builder worker with in-loop visual self-check & structural preservation diff."""
    work_dir.mkdir(parents=True, exist_ok=True)
    out_snap = work_dir / "candidate"
    client = MultimodalLLMClient(cfg)
    steps: list[dict[str, Any]] = []
    env_note = build_sandbox_env_note(image)

    sys_prompt = (
        f"You are Independent Builder Worker {worker_id} holding SOLE WRITE OWNERSHIP over your isolated /out.\n"
        f"YOUR SPECIALIZED STRATEGY: {strategy_directive}\n"
        + env_note + "\n\n" + DUAL_CONTRACT_PROMPT
        + "\nWorkflow: Inspect /input cleanly on turn 1, produce complete deliverables in /out early, "
        "inspect both the structural preservation alarms AND the rendered page PNGs attached after your write, "
        "fix any content/formula/layout flaw, and only set done=true once 100% verified."
    )

    last_done_flag = False
    with OfficeSandbox(input_dir=input_dir, work_root=work_dir / "sb", image=image) as sb:
        inv = sb.quick_inventory()
        user_msg = f"User Task Instruction:\n{instruction}\n\nPre-computed /input File Inventory:\n{inv}\n"
        if grounding_card:
            user_msg += f"\n{grounding_card}\n"
        user_msg += "\nExecute your strategy now and save complete, verified deliverable(s) into /out."

        labeled_inputs = [(f"Reference Input: {p.name}", p) for p in input_images[:3]]
        history: list[dict[str, Any]] = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": _attach_images_content(user_msg, labeled_inputs, max_images=3)},
        ]

        calls = 0
        rendered_once = False
        for turn in range(max_worker_calls):
            if stop_check is not None and stop_check():
                break
            calls += 1
            msg, rec = client.chat(
                role=f"worker_{worker_id}_t{turn+1}",
                messages=history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            code, done_flag, prose = _extract_tool_code(msg)
            last_done_flag = done_flag
            tokens_so_far = sum(r.total_tokens for r in client.receipts)
            if not code:
                err_msg = rec.error or "no_code"
                steps.append({"worker": worker_id, "turn": turn + 1, "error": err_msg})
                if on_step is not None:
                    on_step({
                        "worker": worker_id,
                        "turn": turn + 1,
                        "calls": calls,
                        "done_flag": done_flag,
                        "out_files": [],
                        "alarms": [],
                        "tokens_total": tokens_so_far,
                        "preview_png": None,
                        "error": err_msg,
                    })
                history.append({"role": "user", "content": "Invoke execute_python with valid Python code."})
                continue
            res = sb.exec_python(code)
            sdiff = compute_structural_diff(input_dir, sb.out_dir) if res.out_files else None
            alarms = (sdiff or {}).get("alarms") or []
            steps.append({
                "worker": worker_id,
                "turn": turn + 1,
                "rc": res.returncode,
                "done_flag": done_flag,
                "out_files": list(res.out_files.keys()),
                "integrity_issues": res.integrity,
                "structural_alarms": alarms,
            })
            cid = f"w{worker_id}_{turn+1}"
            history.append({
                "role": "assistant",
                "content": prose or None,
                "tool_calls": [{"id": cid, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})}}],
            })
            alarm_line = f"Structural preservation alarms: {json.dumps(alarms, ensure_ascii=False)}\n" if alarms else ""
            history.append({
                "role": "tool",
                "tool_call_id": cid,
                "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\nIntegrity={res.integrity}\n{alarm_line}{res.output[:5000]}",
            })
            render_imgs: list[tuple[str, Path]] = []
            preview_png: Path | None = None
            if res.out_files and not res.integrity and not rendered_once:
                raw_pngs = _render_candidate_visuals(sb, res.out_files, f"w{worker_id}_preview", max_total_pngs=3)
                render_imgs = [(f"Your Rendered Output ({worker_id}): {p.parent.name}/{p.name}", p) for p in raw_pngs]
                preview_png = raw_pngs[0] if raw_pngs else None
                rendered_once = True
            if on_step is not None:
                on_step({
                    "worker": worker_id,
                    "turn": turn + 1,
                    "calls": calls,
                    "rc": res.returncode,
                    "done_flag": done_flag,
                    "out_files": sorted(res.out_files.keys()),
                    "integrity_issues": res.integrity,
                    "alarms": alarms,
                    "tokens_total": tokens_so_far,
                    "preview_png": preview_png,
                    "error": None,
                })
            if res.out_files and not res.integrity and done_flag and turn >= 1:
                break
            left = max_worker_calls - calls
            if left > 0:

                if res.integrity:
                    nudge = f"Fix OOXML integrity errors ({res.integrity}) now ({left} calls left)."
                elif not res.out_files:
                    if left <= 3:
                        nudge = (
                            f"URGENT DEADLINE: Only {left} calls left and /out is STILL EMPTY! "
                            "Stop pure exploration immediately and write your complete, working deliverable file(s) into /out IN THIS VERY TURN!"
                        )
                    else:
                        nudge = f"/out is still empty! Create ALL requested deliverable file(s) in /out right now ({left} calls left)."
                elif alarms:
                    nudge = (
                        f"Files in /out: {list(res.out_files.keys())}. {left} calls left.\n"
                        f"PRESERVATION ALARMS DETECTED: {json.dumps(alarms, ensure_ascii=False)}.\n"
                        "Inspect whether any alarm reflects unintended damage (lost formulas, dropped sheets/tables/slides/media/macros, missing files) "
                        "AND inspect any attached rendered page image(s) for layout defects. Fix genuine issues or set done=true if 100% verified."
                    )
                else:
                    nudge = (
                        f"Files in /out: {list(res.out_files.keys())}. {left} calls left. "
                        "Inspect both the saved files and any attached rendered PNGs against EVERY C+ and C- requirement, "
                        "fix any gaps, or set done=true if 100% verified."
                    )
                history.append({"role": "user", "content": _attach_images_content(nudge, render_imgs, max_images=3)})

        files = sb.snapshot_out(out_snap)
        integrity: dict[str, list[str]] = {}
        for fname in files:
            ok, issues = validate_ooxml_integrity(out_snap / fname)
            if not ok:
                integrity[fname] = issues
        final_diff = compute_structural_diff(input_dir, out_snap)

    return {
        "worker_id": worker_id,
        "cand_dir": out_snap,
        "files": files,
        "integrity": integrity,
        "structural_diff": final_diff,
        "done_flag": last_done_flag,
        "calls": calls,
        "receipts": client.receipts,
        "steps": steps,
        "history": history,
    }


def _run_grounding_specialist(
    *,
    instruction: str,
    input_dir: Path,
    input_images: list[Path],
    run_dir: Path,
    cfg: LLMConfig,
    image: str,
    calls_used: int,
    steps: list[dict[str, Any]],
) -> tuple[str, list[Any], int]:
    """Stage 1: Optional Scoped Read-Only Grounding Specialist (1 call)."""
    calls_used += 1
    g_client = MultimodalLLMClient(cfg)
    env_note = build_sandbox_env_note(image)
    with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_ground", image=image) as g_sb:
        inv = g_sb.quick_inventory()
        g_sys = (
            "You are a Read-Only Grounding Specialist. Inspect /input files, embedded media, and "
            "attached reference images, and print a compact, coordinate-exact Fact Card + Dual Contract (C+, C-). "
            "NEVER write deliverables.\n" + env_note
        )
        g_user = (
            f"Task Instruction:\n{instruction}\n\n"
            f"Pre-computed File Inventory:\n{inv}\n\n"
            "Write ONE Python script to extract exact coordinates/structure (sheet names, formulas, row/col headers, "
            "slide indices/shapes, docx tables/sections/styles, or PDF text via fitz/pdfplumber/pdftotext). "
            "In your assistant text, transcribe EVERY visual detail from attached images "
            "(red boxes, arrows, labels, numbers, colors, exact layout)."
        )
        labeled = [(f"Reference Input: {p.name}", p) for p in input_images[:4]]
        g_msg, g_rec = g_client.chat(
            role="grounding_specialist",
            messages=[
                {"role": "system", "content": g_sys},
                {"role": "user", "content": _attach_images_content(g_user, labeled, max_images=4)},
            ],
            tools=[EXEC_TOOL],
            tool_choice={"type": "function", "function": {"name": "execute_python"}},
        )
        g_code, _, g_prose = _extract_tool_code(g_msg)
        g_out = ""
        if g_code:
            g_res = g_sb.exec_python(g_code, timeout_sec=65)
            g_out = g_res.output[:5500]
            steps.append({"call": calls_used, "role": "grounding_specialist", "rc": g_res.returncode})
        else:
            steps.append({"call": calls_used, "role": "grounding_specialist", "error": g_rec.error or "no_code"})
        grounding_card = (
            f"=== Grounding Specialist Visual/Contract Notes ===\n{g_prose[:2500]}\n\n"
            f"=== Grounding Specialist Sandbox Inspection ===\n{g_out}"
        )
    return grounding_card, g_client.receipts, calls_used


def _run_pairwise_judge_and_polish(
    *,
    instruction: str,
    input_dir: Path,
    input_files: list[Path],
    input_images: list[Path],
    wa: dict[str, Any],
    wb: dict[str, Any],
    run_dir: Path,
    delivery_dir: Path,
    cfg: LLMConfig,
    image: str,
    calls_used: int,
    max_calls: int,
    all_receipts: list[Any],
    steps: list[dict[str, Any]],
) -> tuple[dict[str, str], dict[str, Any], dict[str, Any] | None, Any, int]:
    """Stages 3 & 4: Rendered-Diff Visual + Executable Pairwise Judge + Optional Bilateral Polish."""
    a_valid = bool(wa["files"]) and not wa["integrity"]
    b_valid = bool(wb["files"]) and not wb["integrity"]
    diff_a = wa.get("structural_diff") or compute_structural_diff(input_dir, wa["cand_dir"])
    diff_b = wb.get("structural_diff") or compute_structural_diff(input_dir, wb["cand_dir"])
    alarms_a = list(diff_a.get("alarms") or [])
    alarms_b = list(diff_b.get("alarms") or [])

    judge_summary: dict[str, Any] = {
        "a_files": list(wa["files"].keys()),
        "b_files": list(wb["files"].keys()),
        "a_valid": a_valid,
        "b_valid": b_valid,
        "a_alarms": alarms_a,
        "b_alarms": alarms_b,
        "winner": None,
        "reason": None,
    }
    winner_key = "A"

    if a_valid and b_valid and wa["files"] == wb["files"]:
        winner_key = "A"
        judge_summary.update(winner="A", reason="byte_identical_candidates")
    elif a_valid and b_valid and calls_used < max_calls:
        j_client = MultimodalLLMClient(cfg)
        env_note = build_sandbox_env_note(image)
        deep_diff = extract_deep_ooxml_semantic_diff(input_dir, wa["cand_dir"], wb["cand_dir"])
        rplan = deep_diff.get("render_plan") or {}
        target_pages = list(rplan.get("target_pages") or [])
        prefer_last = bool(rplan.get("prefer_last_pages", False))

        with DualCandidateSandbox(
            input_dir=input_dir,
            cand_a_dir=wa["cand_dir"],
            cand_b_dir=wb["cand_dir"],
            work_root=run_dir / "sb_judge",
            image=image,
        ) as j_sb:
            # Diff-Guided Targeted Visual Rendering: render the ACTUAL modified slides/pages/chart sheets!
            orig_office = [p.name for p in input_files if p.suffix.lower() not in IMAGE_EXTS]
            pngs_orig = j_sb.render_labeled_pages(
                "/input", orig_office, "orig", "Original /input",
                max_total=1, target_pages=target_pages[:1], prefer_last_pages=False,
            )
            pngs_a = j_sb.render_labeled_pages(
                "/cand_a", wa["files"], "cand_a", "Candidate A",
                max_total=2, target_pages=target_pages[:2], prefer_last_pages=prefer_last,
            )
            pngs_b = j_sb.render_labeled_pages(
                "/cand_b", wb["files"], "cand_b", "Candidate B",
                max_total=2, target_pages=target_pages[:2], prefer_last_pages=prefer_last,
            )
            ref_imgs = [(f"Reference Image: {p.name}", p) for p in input_images[:1]]
            judge_imgs: list[tuple[str, Path]] = ref_imgs + pngs_orig + pngs_a + pngs_b

            a_deep_txt = json.dumps(deep_diff["A"], ensure_ascii=False)[:6000]
            b_deep_txt = json.dumps(deep_diff["B"], ensure_ascii=False)[:6000]

            j_sys = (
                "You are an Epistemically-Isolated Deep OOXML + Visual Pairwise Judge. You have NEVER seen how "
                "Candidate A (/cand_a) or Candidate B (/cand_b) were produced.\n"
                "You receive:\n"
                "  1. Symmetric, deterministic Deep OOXML Semantic Diffs for A and B vs /input (exact chart types/titles/<c:f> series & category refs, "
                "exact changed Excel cells/formulas, exact changed PPTX slides/media/transition uniqueness, exact DOCX tables/drawings/fonts/added-removed paragraphs).\n"
                "  2. Diff-Guided Rendered Visuals of the ACTUAL modified pages/slides/chart sheets ([Original /input], [Candidate A], [Candidate B], plus any reference image).\n"
                "  3. Read-only mounts /input, /cand_a, /cand_b via `execute_python` if you need one targeted verification.\n\n"
                "EVALUATION PROTOCOL (CRITICAL):\n"
                "  - Break the User Task Instruction into an exact checklist of mandatory C+ targets and C- preservation invariants.\n"
                "  - Score BOTH Candidate A and Candidate B independently on EVERY checklist item using verified evidence from the Deep OOXML Diff, visuals, or targeted Python check.\n"
                "  - NEVER favor A over B due to ordering or file byte size! Pay close attention to subtle decisive details: "
                "    chart <c:f> data series & category axis ranges, live Excel formulas vs hardcoded numbers, exact chart types (bar vs col vs pie vs line), "
                "    unique transition effect types vs duplicates, native editable elements vs rasterized/floating overflow, exact fonts/sizes, and unintended deletions/regressions.\n"
                "  - If the Deep OOXML Diff + rendered visuals ALREADY clearly identify the better candidate, call `submit_pairwise_judgment` directly on Turn 1.\n"
                "  - If a decisive detail is NOT visible in the diff summary or renders, call `execute_python` ONCE with a short, clean script (<25 lines, printing concise A vs B facts) and then call `submit_pairwise_judgment` on Turn 2.\n"
                + env_note
            )
            j_user = (
                f"User Task Instruction:\n{instruction}\n\n"
                f"Original /input files: {json.dumps([p.name for p in input_files], ensure_ascii=False)}\n\n"
                f"=== Candidate A (/cand_a) Deep OOXML Semantic Diff ===\n{a_deep_txt}\n\n"
                f"=== Candidate B (/cand_b) Deep OOXML Semantic Diff ===\n{b_deep_txt}\n\n"
                "Compare Candidate A vs Candidate B rigorously against EVERY requirement in the instruction. "
                "Either call `execute_python` for ONE focused check on an unresolved decisive difference, "
                "or call `submit_pairwise_judgment` directly if the evidence above + visuals is already decisive."
            )
            j_history: list[dict[str, Any]] = [
                {"role": "system", "content": j_sys},
                {"role": "user", "content": _attach_images_content(j_user, judge_imgs, max_images=6)},
            ]
            pair_json: dict | None = None
            llm_verdict: dict[str, Any] | None = None
            j_out = ""
            j_rc = -1

            # Turn 1: Judge may either submit verdict immediately OR run one focused Python probe
            calls_used += 1
            allow_probe = (max_calls - calls_used) >= 1
            j_msg, _ = j_client.chat(
                role="pairwise_judge_t1",
                messages=j_history,
                tools=[EXEC_TOOL, JUDGE_TOOL] if allow_probe else [JUDGE_TOOL],
                tool_choice="auto" if allow_probe else {"type": "function", "function": {"name": "submit_pairwise_judgment"}},
            )
            t1_calls = (j_msg or {}).get("tool_calls") or []
            t1_fn_name = (t1_calls[0].get("function") or {}).get("name") if t1_calls else ""

            if t1_fn_name == "submit_pairwise_judgment":
                try:
                    llm_verdict = json.loads(t1_calls[0]["function"]["arguments"])
                except Exception:
                    llm_verdict = None
                steps.append({"call": calls_used, "role": "pairwise_judge_t1_verdict", "verdict": llm_verdict})
            else:
                j_code, _, j_prose = _extract_tool_code(j_msg)
                if j_code:
                    j_rc, j_out = j_sb.exec_python(j_code, timeout_sec=75)
                    pair_json = extract_pairwise_probe_json(j_out)
                steps.append({"call": calls_used, "role": "pairwise_judge_t1_probe", "rc": j_rc, "parsed": bool(pair_json)})
                if calls_used < max_calls:
                    j_cid = "jp_1"
                    if j_code:
                        j_history.append({
                            "role": "assistant",
                            "content": j_prose or None,
                            "tool_calls": [{"id": j_cid, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": j_code})}}],
                        })
                        j_history.append({
                            "role": "tool",
                            "tool_call_id": j_cid,
                            "content": f"Exit={j_rc}\nOutput:\n{j_out[-5500:]}",
                        })
                    j_history.append({
                        "role": "user",
                        "content": (
                            "Now issue your final verdict by calling `submit_pairwise_judgment`. "
                            "Synthesize the Deep OOXML Diff, your targeted probe output, and the rendered visuals fairly for BOTH A and B."
                        ),
                    })
                    calls_used += 1
                    tb_msg, _ = j_client.chat(
                        role="pairwise_judge_t2_verdict",
                        messages=j_history,
                        tools=[JUDGE_TOOL],
                        tool_choice={"type": "function", "function": {"name": "submit_pairwise_judgment"}},
                    )
                    if tb_msg and tb_msg.get("tool_calls"):
                        try:
                            llm_verdict = json.loads(tb_msg["tool_calls"][0]["function"]["arguments"])
                        except Exception:
                            llm_verdict = None
                    steps.append({"call": calls_used, "role": "pairwise_judge_t2_verdict", "verdict": llm_verdict})

            winner_key, reason = pick_pairwise_winner(
                a_files=wa["files"],
                b_files=wb["files"],
                a_integrity=wa["integrity"],
                b_integrity=wb["integrity"],
                probe_json=pair_json,
                llm_judgment=llm_verdict,
                a_alarms=alarms_a,
                b_alarms=alarms_b,
            )
            judge_summary.update(
                winner=winner_key,
                reason=reason,
                probe=pair_json,
                llm_verdict=llm_verdict,
                render_plan=rplan,
            )
        all_receipts.extend(j_client.receipts)
    else:
        winner_key, reason = pick_pairwise_winner(
            a_files=wa["files"],
            b_files=wb["files"],
            a_integrity=wa["integrity"],
            b_integrity=wb["integrity"],
            probe_json=None,
            llm_judgment=None,
            a_alarms=alarms_a,
            b_alarms=alarms_b,
        )
        judge_summary.update(winner=winner_key, reason=reason)

    winner = wa if winner_key == "A" else wb
    audit_verdict = None
    gate_decision = None

    # ---- STAGE 4: Optional Bilateral Polish if budget >= 2 remains & winner exists ----
    if winner["files"] and not winner["integrity"] and (max_calls - calls_used) >= 2:
        p_client = MultimodalLLMClient(cfg)
        with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_polish", image=image) as p_sb:
            p_sb.restore_out(winner["cand_dir"])
            calls_used, audit_verdict, gate_decision = _run_blind_audit_and_arbitration(
                instruction=instruction,
                input_dir=input_dir,
                input_files=input_files,
                input_images=input_images,
                run_dir=run_dir / "polish",
                draft_dir=winner["cand_dir"],
                draft_files=winner["files"],
                builder_sb=p_sb,
                builder_history=list(winner["history"]),
                client=p_client,
                calls_used=calls_used,
                max_calls=max_calls,
                steps=steps,
                image=image,
            )
            final_files = p_sb.snapshot_out(delivery_dir)
        all_receipts.extend(p_client.receipts)
    else:
        if delivery_dir.exists():
            shutil.rmtree(delivery_dir)
        shutil.copytree(winner["cand_dir"], delivery_dir)
        final_files = dict(winner["files"])

    return final_files, judge_summary, audit_verdict, gate_decision, calls_used


def run_cmav_multi(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    cfg: LLMConfig,
    max_calls: int = 18,
    image: str = DEFAULT_IMAGE,
) -> ArmRunResult:
    """Full C-MAV v2 Multi-Agent Harness (Always Parallel A+B + Rendered-Diff Pairwise Judge + Bilateral Polish)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"

    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]
    routing = route_task(instruction, input_dir)
    profile = compute_task_complexity_profile(instruction, input_dir)

    all_receipts: list[Any] = []
    steps: list[dict[str, Any]] = []
    calls_used = 0
    grounding_card = ""

    if profile.use_grounding_specialist and max_calls >= 10:
        grounding_card, g_receipts, calls_used = _run_grounding_specialist(
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            run_dir=run_dir,
            cfg=cfg,
            image=image,
            calls_used=calls_used,
            steps=steps,
        )
        all_receipts.extend(g_receipts)

    reserve_post = 3 if max_calls >= 16 else 2
    avail_for_workers = max(4, max_calls - calls_used - reserve_post)
    per_worker_budget = max(2, avail_for_workers // 2)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        fut_a = pool.submit(
            _run_builder_worker,
            worker_id="A",
            strategy_directive=STRAT_A,
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            grounding_card=grounding_card,
            work_dir=run_dir / "worker_A",
            cfg=cfg,
            max_worker_calls=per_worker_budget,
            image=image,
        )
        fut_b = pool.submit(
            _run_builder_worker,
            worker_id="B",
            strategy_directive=STRAT_B,
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            grounding_card=grounding_card,
            work_dir=run_dir / "worker_B",
            cfg=cfg,
            max_worker_calls=per_worker_budget,
            image=image,
        )
        wa = fut_a.result()
        wb = fut_b.result()

    calls_used += wa["calls"] + wb["calls"]
    all_receipts.extend(wa["receipts"])
    all_receipts.extend(wb["receipts"])
    steps.extend(wa["steps"])
    steps.extend(wb["steps"])

    post_risk_a = compute_post_draft_risk(
        profile=profile,
        input_dir=input_dir,
        cand_dir=wa["cand_dir"],
        out_files=wa["files"],
        integrity=wa["integrity"],
        done_flag=wa["done_flag"],
        calls_used=wa["calls"],
        max_worker_calls=per_worker_budget,
    )

    final_files, judge_summary, audit_verdict, gate_decision, calls_used = _run_pairwise_judge_and_polish(
        instruction=instruction,
        input_dir=input_dir,
        input_files=input_files,
        input_images=input_images,
        wa=wa,
        wb=wb,
        run_dir=run_dir,
        delivery_dir=delivery_dir,
        cfg=cfg,
        image=image,
        calls_used=calls_used,
        max_calls=max_calls,
        all_receipts=all_receipts,
        steps=steps,
    )

    tot = sum(r.total_tokens for r in all_receipts)
    prm = sum(r.prompt_tokens for r in all_receipts)
    cmp_ = sum(r.completion_tokens for r in all_receipts)
    ms = sum(r.elapsed_ms for r in all_receipts)
    return ArmRunResult(
        task_id=task_id,
        arm="cmav_multi",
        model=cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        routing={
            **asdict(routing),
            "complexity_profile": profile.to_dict(),
            "post_draft_risk_a": post_risk_a.to_dict(),
            "pairwise_judge": judge_summary,
        },
        audit_verdict=audit_verdict,
        gate_decision=asdict(gate_decision) if gate_decision else None,
        steps=steps,
    )


def run_adaptive_cmav(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    cfg: LLMConfig,
    max_calls: int = 18,
    image: str = DEFAULT_IMAGE,
    pre_threshold: float = 0.60,
    post_threshold: float = 0.35,
) -> ArmRunResult:
    """Quantified Adaptive Single-vs-Multi C-MAV v2.

    1. Compute zero-LLM pre-execution complexity C_pre in [0, 1].
    2. If C_pre >= pre_threshold -> launch Parallel C-MAV v2 directly (max latency efficiency).
    3. Else -> probe with Worker A first, compute post-draft risk R_post(Y_A) in [0, 1]:
       - If R_post < post_threshold -> accept Single Fast-Path (zero extra multi-agent cost!).
       - Else -> escalate to Worker B + Rendered-Diff Pairwise Judge + Bilateral Polish.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"

    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]
    profile = compute_task_complexity_profile(instruction, input_dir)
    pre_verdict = decide_pre_topology(profile, pre_threshold=pre_threshold)

    all_receipts: list[Any] = []
    steps: list[dict[str, Any]] = []
    calls_used = 0
    grounding_card = ""

    if profile.use_grounding_specialist and max_calls >= 10:
        grounding_card, g_receipts, calls_used = _run_grounding_specialist(
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            run_dir=run_dir,
            cfg=cfg,
            image=image,
            calls_used=calls_used,
            steps=steps,
        )
        all_receipts.extend(g_receipts)

    reserve_post = 3 if max_calls >= 16 else 2
    avail_for_workers = max(4, max_calls - calls_used - reserve_post)
    per_worker_budget = max(2, avail_for_workers // 2)

    if pre_verdict.mode == "parallel_cmav":
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fut_a = pool.submit(
                _run_builder_worker,
                worker_id="A",
                strategy_directive=STRAT_A,
                instruction=instruction,
                input_dir=input_dir,
                input_images=input_images,
                grounding_card=grounding_card,
                work_dir=run_dir / "worker_A",
                cfg=cfg,
                max_worker_calls=per_worker_budget,
                image=image,
            )
            fut_b = pool.submit(
                _run_builder_worker,
                worker_id="B",
                strategy_directive=STRAT_B,
                instruction=instruction,
                input_dir=input_dir,
                input_images=input_images,
                grounding_card=grounding_card,
                work_dir=run_dir / "worker_B",
                cfg=cfg,
                max_worker_calls=per_worker_budget,
                image=image,
            )
            wa = fut_a.result()
            wb = fut_b.result()
        calls_used += wa["calls"] + wb["calls"]
        all_receipts.extend(wa["receipts"])
        all_receipts.extend(wb["receipts"])
        steps.extend(wa["steps"])
        steps.extend(wb["steps"])
        post_risk_a = compute_post_draft_risk(
            profile=profile,
            input_dir=input_dir,
            cand_dir=wa["cand_dir"],
            out_files=wa["files"],
            integrity=wa["integrity"],
            done_flag=wa["done_flag"],
            calls_used=wa["calls"],
            max_worker_calls=per_worker_budget,
        )
        final_files, judge_summary, audit_verdict, gate_decision, calls_used = _run_pairwise_judge_and_polish(
            instruction=instruction,
            input_dir=input_dir,
            input_files=input_files,
            input_images=input_images,
            wa=wa,
            wb=wb,
            run_dir=run_dir,
            delivery_dir=delivery_dir,
            cfg=cfg,
            image=image,
            calls_used=calls_used,
            max_calls=max_calls,
            all_receipts=all_receipts,
            steps=steps,
        )
        gate_verdict = pre_verdict
    else:
        wa = _run_builder_worker(
            worker_id="A",
            strategy_directive=STRAT_A,
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            grounding_card=grounding_card,
            work_dir=run_dir / "worker_A",
            cfg=cfg,
            max_worker_calls=per_worker_budget,
            image=image,
        )
        calls_used += wa["calls"]
        all_receipts.extend(wa["receipts"])
        steps.extend(wa["steps"])
        post_risk_a = compute_post_draft_risk(
            profile=profile,
            input_dir=input_dir,
            cand_dir=wa["cand_dir"],
            out_files=wa["files"],
            integrity=wa["integrity"],
            done_flag=wa["done_flag"],
            calls_used=wa["calls"],
            max_worker_calls=per_worker_budget,
        )
        gate_verdict = decide_post_escalation(
            profile,
            post_risk_a,
            pre_threshold=pre_threshold,
            post_threshold=post_threshold,
        )
        if gate_verdict.mode == "single_fast_path":
            if delivery_dir.exists():
                shutil.rmtree(delivery_dir)
            shutil.copytree(wa["cand_dir"], delivery_dir)
            final_files = dict(wa["files"])
            judge_summary = {"winner": "A", "reason": "adaptive_gate_single_fast_path"}
            audit_verdict = None
            gate_decision = None
        else:
            wb = _run_builder_worker(
                worker_id="B",
                strategy_directive=STRAT_B,
                instruction=instruction,
                input_dir=input_dir,
                input_images=input_images,
                grounding_card=grounding_card,
                work_dir=run_dir / "worker_B",
                cfg=cfg,
                max_worker_calls=per_worker_budget,
                image=image,
            )
            calls_used += wb["calls"]
            all_receipts.extend(wb["receipts"])
            steps.extend(wb["steps"])
            final_files, judge_summary, audit_verdict, gate_decision, calls_used = _run_pairwise_judge_and_polish(
                instruction=instruction,
                input_dir=input_dir,
                input_files=input_files,
                input_images=input_images,
                wa=wa,
                wb=wb,
                run_dir=run_dir,
                delivery_dir=delivery_dir,
                cfg=cfg,
                image=image,
                calls_used=calls_used,
                max_calls=max_calls,
                all_receipts=all_receipts,
                steps=steps,
            )

    tot = sum(r.total_tokens for r in all_receipts)
    prm = sum(r.prompt_tokens for r in all_receipts)
    cmp_ = sum(r.completion_tokens for r in all_receipts)
    ms = sum(r.elapsed_ms for r in all_receipts)
    return ArmRunResult(
        task_id=task_id,
        arm="adaptive_cmav",
        model=cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        routing={
            "adaptive_gate": gate_verdict.to_dict(),
            "complexity_profile": profile.to_dict(),
            "post_draft_risk_a": post_risk_a.to_dict(),
            "pairwise_judge": judge_summary,
        },
        audit_verdict=audit_verdict,
        gate_decision=asdict(gate_decision) if gate_decision else None,
        steps=steps,
    )
