"""D-CERA v2: Dual-Contract, Epistemically-Decoupled, Bilaterally-Arbitrated Multi-Agent Harness.

Zero task-ID hardcoding. Zero rubric leakage.
Supports:
  1. End-to-End Equal-Budget Paired Arms (`strong_single` vs `dcera_multi`) at identical `max_calls`.
  2. Controlled Same-Draft Causal Forking (`run_same_draft_fork`): builds ONE shared Draft Y^(1)
     and forks into:
       - `fork_single`: same Builder continues self-verify/self-refine for remaining calls;
       - `fork_dcera`: Epistemically-Isolated Blind Auditor + Bilateral Evidence Arbitration +
         Arbitrated Monotonic Replay Gate for the EXACT SAME remaining calls.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .llm_client import MultimodalLLMClient
from .sandbox import (
    DEFAULT_IMAGE,
    OfficeSandbox,
    compute_structural_diff,
    encode_image_data_url,
    extract_probe_json,
    run_probe_on_candidate,
    validate_ooxml_integrity,
)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

EXEC_TOOL = {
    "type": "function",
    "function": {
        "name": "execute_python",
        "description": (
            "Execute a Python 3 script inside the isolated Office Linux sandbox. "
            "/input is read-only; /out holds final deliverables; /tmp is scratch."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Complete executable Python 3 script."},
                "done": {
                    "type": "boolean",
                    "description": "Set true only when all deliverables in /out are complete and verified.",
                },
            },
            "required": ["code"],
        },
    },
}

ARBITRATE_TOOL = {
    "type": "function",
    "function": {
        "name": "arbitrate_and_patch",
        "description": (
            "Review every FAIL/REGRESSION counterexample from the Blind Auditor. "
            "Accept genuine bugs/omissions and supply ONE Python surgical patch script to fix them; "
            "explicitly dispute false positives (e.g., if the Auditor wrongly flagged an intentional "
            "requested edit or demanded unrequested fields) WITHOUT reverting valid work."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "accepted_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Check IDs confirmed as real defects to fix in this patch.",
                },
                "disputed_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Check IDs refuted as false positives with instruction-grounded rationale.",
                },
                "dispute_rationale": {
                    "type": "string",
                    "description": "Concise instruction-grounded reason for any disputed_ids.",
                },
                "code": {
                    "type": "string",
                    "description": "Python 3 surgical patch script over /out (leave empty if accepted_ids is empty).",
                },
            },
            "required": ["accepted_ids", "disputed_ids"],
        },
    },
}

SANDBOX_ENV_NOTE = (
    "Sandbox environment facts (exact):\n"
    "- Read-only originals: /input\n"
    "- Final deliverables directory (ONLY final requested files here): /out\n"
    "- Scratch space: /tmp (always pass LibreOffice profile under /tmp)\n"
    "- Installed Python packages: python-docx (docx), openpyxl, python-pptx (pptx), lxml, PIL (Pillow), reportlab, stdlib (zipfile, xml.etree.ElementTree, re, csv, json, subprocess).\n"
    "- NOT installed (DO NOT import): pandas, numpy, matplotlib, pypdf, fitz, pdfplumber, cv2.\n"
    "- Installed CLI tools: libreoffice / soffice, pdftotext, pdftoppm.\n"
    "- To read PDF text use `subprocess.check_output(['pdftotext', '/input/file.pdf', '-'], text=True)`.\n"
    "- Supported delivery extensions: .docx, .xlsx, .xlsm, .pptx, .pdf.\n"
    "- CRITICAL: If the task provides multiple input documents to modify, save EVERY modified document in /out with its exact expected filename.\n"
    "- CRITICAL: Preserve all unrequested content, formatting, slide transitions, logos, headers, formulas, macros, and valid OOXML relationships (_rels)."
)

SANDBOX_ENV_NOTE_V2 = (
    "Sandbox environment facts (exact):\n"
    "- Read-only originals: /input\n"
    "- Final deliverables directory (ONLY final requested files here): /out\n"
    "- Scratch space: /tmp (always pass LibreOffice profile under /tmp)\n"
    "- Installed Python packages: python-docx (docx), openpyxl, python-pptx (pptx), XlsxWriter (xlsxwriter), lxml, PIL (Pillow), reportlab, PyMuPDF (fitz/pymupdf), pdfplumber, pypdf, numpy, pandas, matplotlib, scipy, cv2 (headless), rapidocr_onnxruntime, stdlib.\n"
    "- Installed CLI tools & fonts: libreoffice / soffice, pdftotext, pdftoppm, qpdf, fonts-noto-cjk (Chinese/CJK rendering supported).\n"
    "- Supported delivery extensions: .docx, .xlsx, .xlsm, .pptx, .pdf.\n"
    "- CRITICAL: If the task provides multiple input documents to modify, save EVERY modified document in /out with its exact expected filename.\n"
    "- CRITICAL: Preserve all unrequested content, formatting, slide transitions, logos, headers, live Excel formulas (do NOT replace formulas with static values unless requested), macros (.xlsm), and valid OOXML relationships (_rels)."
)


def build_sandbox_env_note(image: str = DEFAULT_IMAGE) -> str:
    return SANDBOX_ENV_NOTE_V2 if "v2" in image.lower() else SANDBOX_ENV_NOTE

DUAL_CONTRACT_PROMPT = (
    "Decompose the user request into a non-overlapping Dual Deliverable Contract C = (C+, C-):\n"
    "1. C+ (Positive Targets): (a) Container/Identity constraints FIRST (exact output filenames, count of output files, extensions, target sheet names, slide indices, page count); "
    "(b) Content/Data/Style constraints (exact values, unit conversions, formulas, charts, text, borders, alignment, editable shapes, reference image layout).\n"
    "2. C- (Preservation Invariants, strictly disjoint from C+): Untouched files/sheets/slides/cells/logos/transitions/styles/OOXML _rels.\n"
)


@dataclass
class RoutingDecision:
    use_grounding_specialist: bool
    use_blind_auditor: bool
    reasons: list[str]
    input_file_count: int
    image_count: int


@dataclass
class GateDecision:
    adopted_refined: bool
    reason: str
    draft_summary: dict[str, int]
    refined_summary: dict[str, int]
    accepted_ids: list[str] = field(default_factory=list)
    disputed_ids: list[str] = field(default_factory=list)
    regressions: list[str] = field(default_factory=list)


@dataclass
class ArmRunResult:
    task_id: str
    arm: str
    model: str
    status: str
    files: dict[str, str]
    calls_used: int
    max_calls: int
    total_tokens: int
    prompt_tokens: int
    completion_tokens: int
    elapsed_ms: int
    routing: dict[str, Any] | None = None
    audit_verdict: dict[str, Any] | None = None
    gate_decision: dict[str, Any] | None = None
    steps: list[dict[str, Any]] = field(default_factory=list)


def route_task(instruction: str, input_dir: Path) -> RoutingDecision:
    """Observable-feature adaptive router (mirrors Demo 2 TopologyAdmission).

    Dispatches Grounding Specialist ONLY for genuine multimodal image inputs or
    long complex specifications — avoiding builder starvation on plain homogeneous batches.
    """
    files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    images = [p for p in files if p.suffix.lower() in IMAGE_EXTS]
    reasons: list[str] = []

    use_grounding = False
    if images:
        use_grounding = True
        reasons.append(f"multimodal_inputs:{len(images)}_reference_images")
    if len(instruction) >= 500:
        use_grounding = True
        reasons.append(f"long_specification:{len(instruction)}_chars")

    use_auditor = True
    reasons.append("epistemically_isolated_bilateral_audit_enabled")
    return RoutingDecision(
        use_grounding_specialist=use_grounding,
        use_blind_auditor=use_auditor,
        reasons=reasons,
        input_file_count=len(files),
        image_count=len(images),
    )


def _attach_images_content(
    text: str,
    image_paths: list[Path] | list[tuple[str, Path]],
    max_images: int = 4,
) -> str | list[dict[str, Any]]:
    parts: list[dict[str, Any]] = [{"type": "text", "text": text}]
    attached = 0
    for item in image_paths:
        if attached >= max_images:
            break
        if isinstance(item, tuple):
            label, img_path = item
        else:
            img_path = item
            label = img_path.name
        data_url = encode_image_data_url(img_path)
        if data_url:
            parts.append({"type": "text", "text": f"[Image: {label}]"})
            parts.append({"type": "image_url", "image_url": {"url": data_url}})
            attached += 1
    return parts if attached > 0 else text


def _extract_tool_code(msg: dict[str, Any] | None) -> tuple[str | None, bool, str]:
    if not msg:
        return None, False, ""
    text = msg.get("content") or ""
    if isinstance(text, list):
        text = "\n".join(p.get("text", "") for p in text if isinstance(p, dict) and p.get("type") == "text")
    calls = msg.get("tool_calls") or []
    if calls:
        fn = calls[0].get("function") or {}
        raw_args = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            code = args.get("code")
            done = bool(args.get("done", False))
            if isinstance(code, str) and code.strip():
                return code, done, text
        except Exception:
            pass
    m = re.search(r"```(?:python|py)\s*\n(.*?)```", text, re.S)
    if m and m.group(1).strip():
        return m.group(1).strip(), False, text
    return None, False, text


def _extract_arbitration(msg: dict[str, Any] | None) -> tuple[list[str], list[str], str, str]:
    if not msg:
        return [], [], "", ""
    calls = msg.get("tool_calls") or []
    if calls:
        fn = calls[0].get("function") or {}
        raw_args = fn.get("arguments") or "{}"
        try:
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            acc = [str(x) for x in (args.get("accepted_ids") or []) if str(x).strip()]
            disp = [str(x) for x in (args.get("disputed_ids") or []) if str(x).strip()]
            rat = str(args.get("dispute_rationale") or "")
            code = str(args.get("code") or "")
            return acc, disp, rat, code
        except Exception:
            pass
    return [], [], "", ""


def summarize_probe(probe_json: dict | None) -> dict[str, int]:
    counts = {"PASS": 0, "FAIL": 0, "REGRESSION": 0, "UNVERIFIABLE": 0}
    if not probe_json or not isinstance(probe_json.get("checks"), list):
        return counts
    for item in probe_json["checks"]:
        if not isinstance(item, dict):
            continue
        st = str(item.get("status", "UNVERIFIABLE")).upper()
        if st in counts:
            counts[st] += 1
        else:
            counts["UNVERIFIABLE"] += 1
    return counts


def evaluate_monotonic_gate(
    *,
    draft_probe: dict | None,
    refined_probe: dict | None,
    refined_files: dict[str, str],
    refined_integrity_issues: dict[str, list[str]],
    accepted_ids: list[str] | None = None,
    disputed_ids: list[str] | None = None,
) -> GateDecision:
    """Arbitrated Deterministic Differential Replay Gate.

    Adopt Y^(2) if and only if:
      1. Y^(2) is non-empty and passes universal OOXML integrity (zero broken XML/_rels);
      2. Zero regressions: NO check that was PASS on Y^(1) becomes FAIL/REGRESSION on Y^(2);
      3. Strict verified progress on non-disputed checks (or at least one accepted check moves to PASS).
    Disputed false-positive check IDs are excluded from blocking adoption, and if ALL counterexamples
    are disputed (accepted_ids == []), the caller preserves Y^(1) directly without mutation.
    """
    draft_sum = summarize_probe(draft_probe)
    ref_sum = summarize_probe(refined_probe)
    acc = list(accepted_ids or [])
    disp = set(disputed_ids or [])

    if not refined_files:
        return GateDecision(False, "refined_empty_delivery", draft_sum, ref_sum, acc, sorted(disp))
    if refined_integrity_issues:
        return GateDecision(
            False,
            f"refined_ooxml_integrity_failed:{list(refined_integrity_issues.keys())}",
            draft_sum,
            ref_sum,
            acc,
            sorted(disp),
        )
    if not draft_probe or not refined_probe:
        return GateDecision(False, "probe_replay_unparseable", draft_sum, ref_sum, acc, sorted(disp))

    draft_by_id = {
        str(c.get("id")): str(c.get("status", "")).upper()
        for c in (draft_probe.get("checks") or [])
        if isinstance(c, dict) and c.get("id")
    }
    ref_by_id = {
        str(c.get("id")): str(c.get("status", "")).upper()
        for c in (refined_probe.get("checks") or [])
        if isinstance(c, dict) and c.get("id")
    }

    regressions = [
        cid for cid, st in draft_by_id.items()
        if cid not in disp and st == "PASS" and ref_by_id.get(cid) in {"FAIL", "REGRESSION"}
    ]
    if regressions:
        return GateDecision(False, "preservation_or_target_regression_detected", draft_sum, ref_sum, acc, sorted(disp), regressions)

    if acc:
        fixed_accepted = [
            cid for cid in acc
            if draft_by_id.get(cid) in {"FAIL", "REGRESSION", "UNVERIFIABLE"} and ref_by_id.get(cid) == "PASS"
        ]
        if fixed_accepted:
            return GateDecision(True, f"accepted_counterexamples_verified:{fixed_accepted}", draft_sum, ref_sum, acc, sorted(disp))

    # Fallback check across all non-disputed checks
    draft_pass_nd = sum(1 for cid, st in draft_by_id.items() if cid not in disp and st == "PASS")
    ref_pass_nd = sum(1 for cid, st in ref_by_id.items() if cid not in disp and st == "PASS")
    draft_bad_nd = sum(1 for cid, st in draft_by_id.items() if cid not in disp and st in {"FAIL", "REGRESSION"})
    ref_bad_nd = sum(1 for cid, st in ref_by_id.items() if cid not in disp and st in {"FAIL", "REGRESSION"})

    if ref_pass_nd > draft_pass_nd or ref_bad_nd < draft_bad_nd:
        return GateDecision(True, "strict_monotonic_improvement_verified", draft_sum, ref_sum, acc, sorted(disp))
    return GateDecision(False, "no_verified_progress_keep_draft", draft_sum, ref_sum, acc, sorted(disp))


def _render_candidate_visuals(sb: OfficeSandbox, out_files: dict[str, str], tag_prefix: str, max_total_pngs: int = 4) -> list[Path]:
    pngs: list[Path] = []
    for fname in sorted(out_files):
        if len(pngs) >= max_total_pngs:
            break
        per_file = max(1, max_total_pngs - len(pngs))
        prefix = "/candidate" if sb.read_only_out is not None else "/out"
        rendered = sb.render_pages(f"{prefix}/{fname}", f"{tag_prefix}_{fname}", max_pages=per_file)
        pngs.extend(rendered)
    return pngs[:max_total_pngs]


def _usage_totals(client: MultimodalLLMClient) -> tuple[int, int, int, int]:
    total = sum(r.total_tokens for r in client.receipts)
    prompt = sum(r.prompt_tokens for r in client.receipts)
    comp = sum(r.completion_tokens for r in client.receipts)
    ms = sum(r.elapsed_ms for r in client.receipts)
    return total, prompt, comp, ms


def _run_blind_audit_and_arbitration(
    *,
    instruction: str,
    input_dir: Path,
    input_files: list[Path],
    input_images: list[Path],
    run_dir: Path,
    draft_dir: Path,
    draft_files: dict[str, str],
    builder_sb: OfficeSandbox,
    builder_history: list[dict[str, Any]],
    client: MultimodalLLMClient,
    calls_used: int,
    max_calls: int,
    steps: list[dict[str, Any]],
    image: str,
) -> tuple[int, dict[str, Any] | None, GateDecision | None]:
    """Stages 3 & 4 of D-CERA v2: Zero-Leakage Blind Auditor + Bilateral Evidence Arbitration + Monotonic Gate."""
    audit_verdict: dict[str, Any] | None = None
    gate_decision: GateDecision | None = None
    probe_code: str | None = None
    draft_probe_json: dict | None = None

    if not draft_files or (max_calls - calls_used) < 2:
        return calls_used, None, None

    # ---- STAGE 3: Epistemically-Isolated Adversarial Auditor (0% Builder History) ----
    with OfficeSandbox(
        input_dir=input_dir,
        work_root=run_dir / "sb_audit_y1",
        image=image,
        read_only_out=draft_dir,
    ) as a_sb:
        inventory = a_sb.quick_inventory()
        cand_pngs = _render_candidate_visuals(a_sb, draft_files, "audit_y1", max_total_pngs=3)
        audit_images = input_images[:2] + cand_pngs[:3]

        a_sys = (
            "You are an Epistemically-Isolated Adversarial Office Auditor. "
            "You have NEVER seen how the candidate files in /candidate were produced.\n"
            "DO NOT waste your turn listing directories — the exact file inventory is given below.\n"
            "Write ONE complete, self-contained, read-only Python Audit Probe script over /input and /candidate:\n"
            "  1. Check Positive Targets (C+): exact output filenames & file count, extensions, target sheet names, slide indices, "
            "     chart types & valid data refs, text/table edits, unit conversions, borders, alignment, formulas, editable shapes.\n"
            "     QUANTIFIER CONSISTENCY: Respect universal quantifiers AND explicit exceptions (e.g., if 35 slides must be different "
            "     EXCEPT first==last, max unique count is 34, NOT 35!).\n"
            "  2. Check Preservation Invariants (C-): ONLY check preservation on files/sheets/slides/cells NOT targeted by C+!\n"
            "     NON-CONTRADICTION RULE (CRITICAL): NEVER assert that a sheet/document/cell that the user asked to edit must stay "
            "     byte-identical to /input! If the user asked to add/update a row in Sheet X, only check that UNTARGETED rows/styles remain intact.\n"
            "  3. Print ONLY compact JSON wrapped between exact literal markers:\n"
            "     print('PROBE_JSON_START')\n"
            "     print(json.dumps({'checks': [{'id': 'c1_short_id', 'kind': 'target'|'preservation', "
            "'status': 'PASS'|'FAIL'|'REGRESSION'|'UNVERIFIABLE', 'expected': '...', 'observed': '...', 'locator': '...'}]}, ensure_ascii=False))\n"
            "     print('PROBE_JSON_END')\n"
            + build_sandbox_env_note(image)
        )
        a_user = (
            f"User Task Instruction:\n{instruction}\n\n"
            f"Pre-computed File Inventory:\n{inventory}\n\n"
            "Write and execute the complete read-only Python audit probe RIGHT NOW, printing PROBE_JSON_START ... PROBE_JSON_END. "
            "Also note any visual/layout flaws seen in the attached rendered PNGs in your assistant text."
        )
        audit_history: list[dict[str, Any]] = [
            {"role": "system", "content": a_sys},
            {"role": "user", "content": _attach_images_content(a_user, audit_images, max_images=4)},
        ]

        max_audit_turns = 2 if (max_calls - calls_used) >= 3 else 1
        a_prose_all = ""
        for a_turn in range(max_audit_turns):
            calls_used += 1
            a_msg, a_rec = client.chat(
                role=f"blind_auditor_{a_turn+1}",
                messages=audit_history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            a_code, _, a_prose = _extract_tool_code(a_msg)
            if a_prose:
                a_prose_all = (a_prose_all + "\n" + a_prose).strip()
            if not a_code:
                steps.append({"call": calls_used, "role": "blind_auditor", "error": a_rec.error or "no_probe_code"})
                break
            a_res = a_sb.exec_python(a_code, timeout_sec=65)
            parsed = extract_probe_json(a_res.output)
            probe_code = a_code
            draft_probe_json = parsed
            audit_verdict = {
                "rc": a_res.returncode,
                "summary": summarize_probe(parsed),
                "parsed": parsed,
                "visual_notes": a_prose_all[:1500],
                "raw_tail": a_res.output[-1500:],
            }
            steps.append({
                "call": calls_used,
                "role": "blind_auditor",
                "rc": a_res.returncode,
                "probe_summary": audit_verdict["summary"],
            })
            if parsed and parsed.get("checks"):
                break
            if a_turn + 1 < max_audit_turns:
                cid = f"audit_{a_turn+1}"
                audit_history.append({
                    "role": "assistant",
                    "content": a_prose or None,
                    "tool_calls": [{"id": cid, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": a_code})}}],
                })
                audit_history.append({
                    "role": "tool",
                    "tool_call_id": cid,
                    "content": f"Exit={a_res.returncode}\nOutput:\n{a_res.output[:5000]}",
                })
                audit_history.append({
                    "role": "user",
                    "content": (
                        "Your script did not emit valid PROBE_JSON_START ... PROBE_JSON_END with non-empty 'checks'. "
                        "Emit the final self-contained read-only probe cleanly now."
                    ),
                })

    # ---- STAGE 4: Bilateral Evidence Arbitration + Monotonic Differential Replay Gate ----
    draft_sum = summarize_probe(draft_probe_json)
    has_counterexamples = (draft_sum["FAIL"] + draft_sum["REGRESSION"]) > 0
    if not (probe_code and has_counterexamples and calls_used < max_calls):
        return calls_used, audit_verdict, None

    failing_items = [
        c for c in (draft_probe_json.get("checks") or [])
        if isinstance(c, dict) and str(c.get("status", "")).upper() in {"FAIL", "REGRESSION"}
    ]
    passing_ids = [
        c.get("id") for c in (draft_probe_json.get("checks") or [])
        if isinstance(c, dict) and str(c.get("status", "")).upper() == "PASS"
    ]
    arb_prompt = (
        "An independent Blind Auditor ran a read-only verification probe against your /out deliverables.\n"
        f"PASSED checks (preserve these): {json.dumps(passing_ids, ensure_ascii=False)}\n"
        f"FLAGGED counterexamples (FAIL / REGRESSION):\n{json.dumps(failing_items, ensure_ascii=False, indent=2)}\n"
    )
    if audit_verdict and audit_verdict.get("visual_notes"):
        arb_prompt += f"\nAuditor visual notes:\n{audit_verdict['visual_notes'][:900]}\n"
    arb_prompt += (
        "\nBILATERAL ARBITRATION PROTOCOL (CRITICAL):\n"
        "1. Carefully check EACH flagged item against the ORIGINAL user instruction.\n"
        "2. If an item is a GENUINE omission, bug, missing file/element, or unintended regression -> put its id in `accepted_ids` and write a minimal surgical Python patch in `code` to fix it cleanly without breaking any PASSED check.\n"
        "3. If an item is an AUDITOR FALSE POSITIVE (for example: the Auditor wrongly flagged your valid requested edit as a 'regression', demanded unrequested raw fields, or miscounted an explicit exception) -> put its id in `disputed_ids` with exact rationale in `dispute_rationale` and DO NOT revert your valid work!\n"
        "4. If ALL flagged items are false positives, set `accepted_ids=[]` and `code=''` to preserve your valid draft."
    )
    builder_history.append({"role": "user", "content": arb_prompt})

    best_dir = draft_dir
    best_probe_json = draft_probe_json
    patch_attempt = 0
    while calls_used < max_calls and patch_attempt < 2:
        patch_attempt += 1
        calls_used += 1
        p_msg, p_rec = client.chat(
            role=f"bilateral_arbitrator_{patch_attempt}",
            messages=builder_history,
            tools=[ARBITRATE_TOOL],
            tool_choice={"type": "function", "function": {"name": "arbitrate_and_patch"}},
        )
        acc_ids, disp_ids, rationale, p_code = _extract_arbitration(p_msg)
        steps.append({
            "call": calls_used,
            "role": "bilateral_arbitrator",
            "attempt": patch_attempt,
            "accepted_ids": acc_ids,
            "disputed_ids": disp_ids,
            "has_code": bool(p_code.strip()),
            "error": p_rec.error,
        })
        if not acc_ids or not p_code.strip():
            # Builder refuted all flagged counterexamples as false positives -> preserve Draft Y^(1)!
            gate_decision = GateDecision(
                adopted_refined=False,
                reason="all_counterexamples_disputed_preserve_draft",
                draft_summary=summarize_probe(best_probe_json),
                refined_summary=summarize_probe(best_probe_json),
                accepted_ids=acc_ids,
                disputed_ids=disp_ids,
            )
            break

        p_res = builder_sb.exec_python(p_code)
        call_id = f"arb_{calls_used}"
        builder_history.append({
            "role": "assistant",
            "content": None,
            "tool_calls": [{
                "id": call_id,
                "type": "function",
                "function": {
                    "name": "arbitrate_and_patch",
                    "arguments": json.dumps({
                        "accepted_ids": acc_ids,
                        "disputed_ids": disp_ids,
                        "dispute_rationale": rationale,
                        "code": p_code,
                    }, ensure_ascii=False),
                },
            }],
        })
        builder_history.append({
            "role": "tool",
            "tool_call_id": call_id,
            "content": f"Exit={p_res.returncode}\nFiles={list(p_res.out_files.keys())}\nIntegrity={p_res.integrity}\n{p_res.output[:4000]}",
        })
        if p_res.returncode != 0 or not p_res.out_files or p_res.integrity:
            builder_sb.restore_out(best_dir)
            if calls_used < max_calls and patch_attempt < 2:
                builder_history.append({"role": "user", "content": "Patch script hit a runtime or integrity error. Fix it cleanly now."})
            continue

        attempt_dir = run_dir / f"refined_y2_try{patch_attempt}"
        refined_files = builder_sb.snapshot_out(attempt_dir)
        refined_integrity: dict[str, list[str]] = {}
        for fname in refined_files:
            ok, issues = validate_ooxml_integrity(attempt_dir / fname)
            if not ok:
                refined_integrity[fname] = issues

        _, _, refined_probe_json = run_probe_on_candidate(
            input_dir=input_dir,
            candidate_dir=attempt_dir,
            probe_code=probe_code,
            work_root=run_dir / f"sb_gate_try{patch_attempt}",
            image=image,
        )
        gate_decision = evaluate_monotonic_gate(
            draft_probe=best_probe_json,
            refined_probe=refined_probe_json,
            refined_files=refined_files,
            refined_integrity_issues=refined_integrity,
            accepted_ids=acc_ids,
            disputed_ids=disp_ids,
        )
        if gate_decision.adopted_refined:
            best_dir = attempt_dir
            best_probe_json = refined_probe_json
            break
        builder_sb.restore_out(best_dir)
        if calls_used < max_calls and patch_attempt < 2 and refined_probe_json:
            still_acc_fail = [
                c for c in (refined_probe_json.get("checks") or [])
                if isinstance(c, dict) and c.get("id") in set(acc_ids) and str(c.get("status", "")).upper() != "PASS"
            ]
            if still_acc_fail:
                builder_history.append({
                    "role": "user",
                    "content": (
                        f"Gate rolled back ({gate_decision.reason}, regressions={gate_decision.regressions}). "
                        f"Accepted checks still failing:\n{json.dumps(still_acc_fail, ensure_ascii=False, indent=2)}\n"
                        "Fix cleanly or dispute if invalid."
                    ),
                })

    builder_sb.restore_out(best_dir)
    return calls_used, audit_verdict, gate_decision


# ---------------------------------------------------------------------------
# ARM S: Strong Single-Agent Baseline (Equal Budget, Equal Tools, Equal Vision)
# ---------------------------------------------------------------------------
def run_strong_single(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    client: MultimodalLLMClient,
    max_calls: int = 10,
    image: str = DEFAULT_IMAGE,
) -> ArmRunResult:
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"
    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]

    env_note = build_sandbox_env_note(image)
    system = (
        "You are an expert Office document automation engineer. Complete the user's office task accurately.\n"
        + env_note + "\n\n" + DUAL_CONTRACT_PROMPT
        + "\nWorkflow: (1) Inspect /input structure thoroughly; (2) Create/edit ALL requested files in /out; "
        "(3) Write a verification script to check every C+ requirement and C- preservation invariant, inspect any "
        "structural preservation alarms & rendered visuals, then fix any issues.\n"
        "Always use the execute_python tool."
    )
    steps: list[dict[str, Any]] = []
    calls_used = 0
    rendered_once = False

    with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_single", image=image) as sb:
        inv = sb.quick_inventory()
        user_intro = (
            f"User Task Instruction:\n{instruction}\n\n"
            f"Pre-computed /input File Inventory:\n{inv}\n\n"
            "Start by inspecting any needed details in /input and planning your Dual Contract (C+ targets and C- preservation invariants)."
        )
        history: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": _attach_images_content(user_intro, input_images, max_images=3)},
        ]

        for turn in range(max_calls):
            calls_used += 1
            msg, receipt = client.chat(
                role=f"single_turn_{turn+1}",
                messages=history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            code, done_flag, prose = _extract_tool_code(msg)
            if not code:
                steps.append({"turn": turn + 1, "role": "single", "error": receipt.error or "no_tool_code"})
                history.append({"role": "user", "content": "You must invoke execute_python with valid Python code."})
                continue

            res = sb.exec_python(code)
            steps.append({
                "turn": turn + 1,
                "role": "single",
                "rc": res.returncode,
                "done_flag": done_flag,
                "out_files": list(res.out_files.keys()),
                "integrity_issues": res.integrity,
                "output_tail": res.output[-1500:],
            })
            call_id = f"single_{turn+1}"
            history.append({
                "role": "assistant",
                "content": prose or None,
                "tool_calls": [{
                    "id": call_id,
                    "type": "function",
                    "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})},
                }],
            })
            sdiff = compute_structural_diff(input_dir, sb.out_dir) if res.out_files else None
            alarm_line = (
                f"Structural preservation alarms: {json.dumps(sdiff['alarms'], ensure_ascii=False)}\n"
                if (sdiff and sdiff.get("alarms"))
                else ""
            )
            feedback = (
                f"Exit code: {res.returncode}\n"
                f"Files currently in /out: {json.dumps(list(res.out_files.keys()), ensure_ascii=False)}\n"
                f"OOXML integrity issues: {json.dumps(res.integrity, ensure_ascii=False)}\n"
                + alarm_line
                + f"Stdout/Stderr:\n{res.output[:5500]}"
            )
            history.append({"role": "tool", "tool_call_id": call_id, "content": feedback})

            if done_flag and res.out_files and not res.integrity and turn >= 1:
                break

            remaining = max_calls - calls_used
            if remaining <= 0:
                break

            render_imgs: list[Path] = []
            if res.out_files and not res.integrity and not rendered_once:
                render_imgs = _render_candidate_visuals(sb, res.out_files, "single_preview", max_total_pngs=3)
                rendered_once = True

            if not res.out_files:
                if remaining <= 3:
                    nudge = (
                        f"URGENT DEADLINE: Only {remaining} calls left and /out is STILL EMPTY! "
                        "Stop pure exploration immediately and write your complete, working deliverable file(s) into /out IN THIS VERY TURN!"
                    )
                else:
                    nudge = f"You have {remaining} calls left and /out is still empty. Create the requested deliverable file(s) in /out now."
            elif res.integrity:
                nudge = f"CRITICAL: OOXML integrity check failed ({res.integrity}). Fix all broken XML/relationships in /out ({remaining} calls left)."
            elif remaining == 1:
                nudge = "Final call remaining. Verify every C+ requirement and C- preservation invariant on /out, apply any final fix, and leave only clean final deliverables in /out."
            else:
                nudge = (
                    f"Deliverables exist in /out ({list(res.out_files.keys())}). {remaining} calls left. "
                    "Inspect the actual saved file(s) (and attached visual render if present) against EVERY requirement "
                    "in C+ and C-. Fix any discrepancy or set done=true if 100% verified."
                )
            history.append({"role": "user", "content": _attach_images_content(nudge, render_imgs, max_images=3)})

        final_files = sb.snapshot_out(delivery_dir)

    tot, prm, cmp_, ms = _usage_totals(client)
    return ArmRunResult(
        task_id=task_id,
        arm="strong_single",
        model=client.cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        steps=steps,
    )


# ---------------------------------------------------------------------------
# ARM M: D-CERA v2 (End-to-End Equal Budget)
# ---------------------------------------------------------------------------
def run_dcera_multi(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    client: MultimodalLLMClient,
    max_calls: int = 10,
    image: str = DEFAULT_IMAGE,
) -> ArmRunResult:
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"
    draft_dir = run_dir / "draft_y1"

    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]
    routing = route_task(instruction, input_dir)

    steps: list[dict[str, Any]] = []
    calls_used = 0
    grounding_card = ""

    # ---- STAGE 1: Optional Scoped Read-Only Grounding Specialist (1 call) ----
    if routing.use_grounding_specialist and max_calls >= 6:
        calls_used += 1
        with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_ground", image=image) as g_sb:
            inv = g_sb.quick_inventory()
            g_sys = (
                "You are a Read-Only Grounding Specialist. Your ONLY job is to inspect /input files and "
                "attached reference images, and print a compact, coordinate-exact Fact Card + Dual Contract (C+, C-) "
                "for the downstream Builder. NEVER write deliverables.\n" + SANDBOX_ENV_NOTE
            )
            g_user = (
                f"Task Instruction:\n{instruction}\n\n"
                f"Pre-computed File Inventory:\n{inv}\n\n"
                "Write ONE Python script to inspect exact coordinates/structure (sheet names, row/col headers, slide indices/shapes/transitions, "
                "docx tables/sections, or pdftotext) and print a structured summary. "
                "Also in your assistant text, transcribe EVERY visual detail from any attached reference image "
                "(red boxes, arrows, labels, numbers, colors, exact words)."
            )
            g_msg, g_rec = client.chat(
                role="grounding_specialist",
                messages=[
                    {"role": "system", "content": g_sys},
                    {"role": "user", "content": _attach_images_content(g_user, input_images, max_images=4)},
                ],
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            g_code, _, g_prose = _extract_tool_code(g_msg)
            g_out = ""
            if g_code:
                g_res = g_sb.exec_python(g_code, timeout_sec=65)
                g_out = g_res.output[:5500]
                steps.append({"call": calls_used, "role": "grounding_specialist", "rc": g_res.returncode, "output_tail": g_out[-1200:]})
            else:
                steps.append({"call": calls_used, "role": "grounding_specialist", "error": g_rec.error or "no_code"})
            grounding_card = (
                f"=== Grounding Specialist Visual/Contract Notes ===\n{g_prose[:2500]}\n\n"
                f"=== Grounding Specialist Sandbox Inspection ===\n{g_out}"
            )

    # ---- STAGE 2: Single-Writer Primary Builder -> Draft Y^(1) ----
    # Reserve only 2 calls (1 Auditor + 1 Arbitrated Patch) so Builder is NEVER starved!
    reserve = 2 if (routing.use_blind_auditor and max_calls >= 6) else 0
    builder_max_calls = max(4, max_calls - calls_used - reserve)

    b_sys = (
        "You are the Primary Builder holding SOLE WRITE OWNERSHIP over /out.\n"
        + SANDBOX_ENV_NOTE + "\n\n" + DUAL_CONTRACT_PROMPT
        + "\nProduce complete, OOXML-clean deliverable(s) in /out accurately. "
        "Verify your saved file(s) in /out before setting done=true."
    )

    with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_builder", image=image) as b_sb:
        inv = b_sb.quick_inventory()
        b_user = f"User Task Instruction:\n{instruction}\n\nPre-computed /input File Inventory:\n{inv}\n"
        if grounding_card:
            b_user += f"\n{grounding_card}\n\nUse these verified coordinates/visual facts directly to build ALL requested deliverable(s) in /out."
        else:
            b_user += "\nInspect /input thoroughly and build ALL requested deliverable(s) in /out."

        builder_history: list[dict[str, Any]] = [
            {"role": "system", "content": b_sys},
            {"role": "user", "content": _attach_images_content(b_user, input_images, max_images=3)},
        ]

        builder_calls = 0
        while builder_calls < builder_max_calls and calls_used < max_calls:
            calls_used += 1
            builder_calls += 1
            msg, rec = client.chat(
                role=f"primary_builder_{builder_calls}",
                messages=builder_history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            code, done_flag, prose = _extract_tool_code(msg)
            if not code:
                steps.append({"call": calls_used, "role": "primary_builder", "error": rec.error or "no_code"})
                builder_history.append({"role": "user", "content": "Invoke execute_python with valid Python code."})
                continue

            res = b_sb.exec_python(code)
            steps.append({
                "call": calls_used,
                "role": "primary_builder",
                "rc": res.returncode,
                "done_flag": done_flag,
                "out_files": list(res.out_files.keys()),
                "integrity_issues": res.integrity,
                "output_tail": res.output[-1500:],
            })
            call_id = f"builder_{builder_calls}"
            builder_history.append({
                "role": "assistant",
                "content": prose or None,
                "tool_calls": [{
                    "id": call_id,
                    "type": "function",
                    "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})},
                }],
            })
            builder_history.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": (
                    f"Exit code: {res.returncode}\n"
                    f"Files in /out: {json.dumps(list(res.out_files.keys()), ensure_ascii=False)}\n"
                    f"OOXML integrity issues: {json.dumps(res.integrity, ensure_ascii=False)}\n"
                    f"Output:\n{res.output[:5500]}"
                ),
            })

            if res.out_files and not res.integrity and done_flag and builder_calls >= 2:
                break
            left = builder_max_calls - builder_calls
            if left > 0:
                if res.integrity:
                    builder_history.append({"role": "user", "content": f"Fix OOXML integrity errors immediately ({res.integrity}). {left} builder calls left."})
                elif not res.out_files:
                    builder_history.append({"role": "user", "content": f"/out is still empty. Create the requested deliverable file(s) in /out now ({left} builder calls left)."})
                else:
                    builder_history.append({"role": "user", "content": f"Deliverables exist in /out ({list(res.out_files.keys())}). {left} builder calls left. Verify completeness and fix any gaps, or set done=true for independent audit."})

        draft_files = b_sb.snapshot_out(draft_dir)

        # ATLAS rule: if no draft yet, spend remaining budget on Builder rescue rather than auditing empty output.
        while not draft_files and calls_used < max_calls:
            calls_used += 1
            builder_calls += 1
            builder_history.append({"role": "user", "content": "URGENT: /out has NO deliverable yet. Save the requested file(s) into /out right now."})
            msg, rec = client.chat(
                role=f"primary_builder_rescue_{builder_calls}",
                messages=builder_history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            code, _, prose = _extract_tool_code(msg)
            if not code:
                steps.append({"call": calls_used, "role": "primary_builder_rescue", "error": rec.error or "no_code"})
                continue
            res = b_sb.exec_python(code)
            steps.append({"call": calls_used, "role": "primary_builder_rescue", "rc": res.returncode, "out_files": list(res.out_files.keys()), "integrity_issues": res.integrity})
            call_id = f"rescue_{builder_calls}"
            builder_history.append({"role": "assistant", "content": prose or None, "tool_calls": [{"id": call_id, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": code})}}]})
            builder_history.append({"role": "tool", "tool_call_id": call_id, "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\n{res.output[:4000]}"})
            draft_files = b_sb.snapshot_out(draft_dir)

        # ---- STAGES 3 & 4: Blind Auditor + Bilateral Arbitration + Monotonic Gate ----
        calls_used, audit_verdict, gate_decision = _run_blind_audit_and_arbitration(
            instruction=instruction,
            input_dir=input_dir,
            input_files=input_files,
            input_images=input_images,
            run_dir=run_dir,
            draft_dir=draft_dir,
            draft_files=draft_files,
            builder_sb=b_sb,
            builder_history=builder_history,
            client=client,
            calls_used=calls_used,
            max_calls=max_calls,
            steps=steps,
            image=image,
        )
        final_files = b_sb.snapshot_out(delivery_dir)

    tot, prm, cmp_, ms = _usage_totals(client)
    return ArmRunResult(
        task_id=task_id,
        arm="dcera_multi",
        model=client.cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        routing=asdict(routing),
        audit_verdict=audit_verdict,
        gate_decision=asdict(gate_decision) if gate_decision else None,
        steps=steps,
    )


# ---------------------------------------------------------------------------
# CAUSAL SAME-DRAFT FORKING (Zero Builder Variance: Single Self-Check vs D-CERA v2)
# ---------------------------------------------------------------------------
def run_same_draft_fork(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    fork_root: Path,
    cfg: Any,
    draft_budget: int = 6,
    post_budget: int = 3,
    image: str = DEFAULT_IMAGE,
) -> tuple[ArmRunResult, ArmRunResult]:
    """Build ONE shared Draft Y^(1) (up to `draft_budget` calls), then fork identically:

      - `fork_single`: same Builder continues self-verify/self-refine for `post_budget` calls;
      - `fork_dcera`: D-CERA v2 Blind Auditor + Bilateral Evidence Arbitration + Monotonic Gate
        for the EXACT SAME `post_budget` calls.

    Total max calls for BOTH arms = `draft_budget + post_budget`, ZERO sampling variance on Y^(1)!
    """
    fork_root.mkdir(parents=True, exist_ok=True)
    shared_draft_dir = fork_root / "shared_draft_y1"
    single_dir = fork_root / "fork_single"
    dcera_dir = fork_root / "fork_dcera"
    single_dir.mkdir(parents=True, exist_ok=True)
    dcera_dir.mkdir(parents=True, exist_ok=True)

    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]

    shared_client = MultimodalLLMClient(cfg)
    shared_steps: list[dict[str, Any]] = []
    shared_calls = 0

    b_sys = (
        "You are an expert Office document automation engineer. Complete the user's office task accurately.\n"
        + SANDBOX_ENV_NOTE + "\n\n" + DUAL_CONTRACT_PROMPT
        + "\nCreate ALL requested deliverable(s) in /out accurately. Set done=true once your initial complete draft is saved in /out."
    )

    with OfficeSandbox(input_dir=input_dir, work_root=fork_root / "sb_shared", image=image) as sb:
        inv = sb.quick_inventory()
        b_user = (
            f"User Task Instruction:\n{instruction}\n\n"
            f"Pre-computed /input File Inventory:\n{inv}\n\n"
            "Inspect /input and build a complete initial deliverable draft in /out."
        )
        shared_history: list[dict[str, Any]] = [
            {"role": "system", "content": b_sys},
            {"role": "user", "content": _attach_images_content(b_user, input_images, max_images=3)},
        ]

        while shared_calls < draft_budget:
            shared_calls += 1
            msg, rec = shared_client.chat(
                role=f"shared_builder_{shared_calls}",
                messages=shared_history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            code, done_flag, prose = _extract_tool_code(msg)
            if not code:
                shared_steps.append({"call": shared_calls, "role": "shared_builder", "error": rec.error or "no_code"})
                shared_history.append({"role": "user", "content": "Invoke execute_python with valid Python code."})
                continue
            res = sb.exec_python(code)
            shared_steps.append({
                "call": shared_calls,
                "role": "shared_builder",
                "rc": res.returncode,
                "done_flag": done_flag,
                "out_files": list(res.out_files.keys()),
                "integrity_issues": res.integrity,
            })
            cid = f"shared_{shared_calls}"
            shared_history.append({
                "role": "assistant",
                "content": prose or None,
                "tool_calls": [{"id": cid, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})}}],
            })
            shared_history.append({
                "role": "tool",
                "tool_call_id": cid,
                "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\nIntegrity={res.integrity}\n{res.output[:5500]}",
            })
            if res.out_files and not res.integrity and done_flag and shared_calls >= 2:
                break
            left = draft_budget - shared_calls
            if left > 0:
                if res.integrity:
                    shared_history.append({"role": "user", "content": f"Fix OOXML integrity errors ({res.integrity}). {left} calls left."})
                elif not res.out_files:
                    shared_history.append({"role": "user", "content": f"/out is empty. Save requested deliverable(s) in /out ({left} calls left)."})
                else:
                    shared_history.append({"role": "user", "content": f"Files saved: {list(res.out_files.keys())}. {left} draft calls left. Finish initial draft or set done=true."})

        draft_files = sb.snapshot_out(shared_draft_dir)

    max_total = shared_calls + post_budget

    # ---- FORK 1: Strong Single Self-Check (same Builder continues for post_budget calls) ----
    s_client = MultimodalLLMClient(cfg)
    s_client.receipts.extend(shared_client.receipts)
    s_history = list(shared_history)
    s_steps = list(shared_steps)
    s_calls = shared_calls

    with OfficeSandbox(input_dir=input_dir, work_root=single_dir / "sb_post", image=image) as s_sb:
        s_sb.restore_out(shared_draft_dir)
        render_imgs = _render_candidate_visuals(s_sb, draft_files, "fork_single_vis", max_total_pngs=3) if draft_files else []
        s_history.append({
            "role": "user",
            "content": _attach_images_content(
                f"You now have {post_budget} verification & refinement calls left. "
                "Thoroughly verify EVERY C+ requirement and C- preservation invariant on /out "
                "(and the attached visual render if present), fix any defects, or set done=true if 100% verified.",
                render_imgs,
                max_images=3,
            ),
        })
        for step_i in range(post_budget):
            s_calls += 1
            msg, rec = s_client.chat(
                role=f"fork_single_post_{step_i+1}",
                messages=s_history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
            )
            code, done_flag, prose = _extract_tool_code(msg)
            if not code:
                s_steps.append({"call": s_calls, "role": "fork_single_post", "error": rec.error or "no_code"})
                break
            res = s_sb.exec_python(code)
            s_steps.append({"call": s_calls, "role": "fork_single_post", "rc": res.returncode, "done_flag": done_flag, "out_files": list(res.out_files.keys()), "integrity_issues": res.integrity})
            cid = f"fsp_{step_i+1}"
            s_history.append({"role": "assistant", "content": prose or None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})}}]})
            s_history.append({"role": "tool", "tool_call_id": cid, "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\nIntegrity={res.integrity}\n{res.output[:5000]}"})
            if done_flag and res.out_files and not res.integrity:
                break
            if step_i + 1 < post_budget:
                s_history.append({"role": "user", "content": f"{post_budget - step_i - 1} call(s) left. Fix any remaining issue or set done=true."})
        s_final = s_sb.snapshot_out(single_dir / "delivery")

    st, sp, sc, sm = _usage_totals(s_client)
    res_single = ArmRunResult(
        task_id=task_id,
        arm="fork_single",
        model=cfg.model,
        status="submitted" if s_final else "no_submission",
        files=s_final,
        calls_used=s_calls,
        max_calls=max_total,
        total_tokens=st,
        prompt_tokens=sp,
        completion_tokens=sc,
        elapsed_ms=sm,
        steps=s_steps,
    )

    # ---- FORK 2: D-CERA v2 Blind Auditor + Bilateral Arbitration + Monotonic Gate ----
    m_client = MultimodalLLMClient(cfg)
    m_client.receipts.extend(shared_client.receipts)
    m_history = list(shared_history)
    m_steps = list(shared_steps)
    m_calls = shared_calls

    with OfficeSandbox(input_dir=input_dir, work_root=dcera_dir / "sb_post", image=image) as m_sb:
        m_sb.restore_out(shared_draft_dir)
        if draft_files:
            m_calls, audit_verdict, gate_decision = _run_blind_audit_and_arbitration(
                instruction=instruction,
                input_dir=input_dir,
                input_files=input_files,
                input_images=input_images,
                run_dir=dcera_dir,
                draft_dir=shared_draft_dir,
                draft_files=draft_files,
                builder_sb=m_sb,
                builder_history=m_history,
                client=m_client,
                calls_used=m_calls,
                max_calls=max_total,
                steps=m_steps,
                image=image,
            )
        else:
            audit_verdict, gate_decision = None, None
            # No draft -> spend post_budget on Builder rescue (symmetric with fork_single)
            for r_i in range(post_budget):
                m_calls += 1
                m_history.append({"role": "user", "content": "URGENT: /out has NO file yet. Save the requested deliverable(s) into /out right now."})
                msg, rec = m_client.chat(role=f"fork_dcera_rescue_{r_i+1}", messages=m_history, tools=[EXEC_TOOL], tool_choice={"type": "function", "function": {"name": "execute_python"}})
                code, _, prose = _extract_tool_code(msg)
                if not code:
                    break
                res = m_sb.exec_python(code)
                m_steps.append({"call": m_calls, "role": "fork_dcera_rescue", "rc": res.returncode, "out_files": list(res.out_files.keys())})
                cid = f"fdr_{r_i+1}"
                m_history.append({"role": "assistant", "content": prose or None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": "execute_python", "arguments": json.dumps({"code": code})}}]})
                m_history.append({"role": "tool", "tool_call_id": cid, "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\n{res.output[:4000]}"})
                if res.out_files and not res.integrity:
                    break
        m_final = m_sb.snapshot_out(dcera_dir / "delivery")

    mt, mp, mc, mm = _usage_totals(m_client)
    res_dcera = ArmRunResult(
        task_id=task_id,
        arm="fork_dcera",
        model=cfg.model,
        status="submitted" if m_final else "no_submission",
        files=m_final,
        calls_used=m_calls,
        max_calls=max_total,
        total_tokens=mt,
        prompt_tokens=mp,
        completion_tokens=mc,
        elapsed_ms=mm,
        audit_verdict=audit_verdict,
        gate_decision=asdict(gate_decision) if gate_decision else None,
        steps=m_steps,
    )

    return res_single, res_dcera
