"""Classic Multi-Agent Baselines for head-to-head comparison on OfficeVal.

Implements three recognizable, canonical Multi-Agent architectures under identical
model lock (`deepseek-v4.1-flash`), sandbox (`officeval-lab:noble-v2`), and
LLM call budget (`max_calls=20`):

1. `plan_exec`: Plan-and-Execute / Orchestrator-Workers (Planner decomposes the
   task into <=3 disjoint subtasks; isolated Workers execute them in parallel
   sandboxes; a Synthesizer integrates all staged subtask outputs into /out).
2. `actor_critic`: Sequential Actor-Critic / Reflexion (Actor drafts in /out;
   Critic reviews structural summary + rendered visuals via structured critique;
   Actor iteratively revises up to 3 Actor-Critic rounds).
3. `homo_bon`: Homogeneous Best-of-2 + Plain Visual Judge (Two identical neutral
   workers sample independent candidates; a plain multimodal visual judge picks
   Candidate 1 vs Candidate 2 without Deep OOXML Semantic Diff, heterogeneous
   dual contracts, executable probes, or monotonic replay polish).

None of these baselines receive benchmark rubrics, verifier code, or C-MAV
artifacts (zero cheat).
"""

from __future__ import annotations

import concurrent.futures
import json
import shutil
import threading
from pathlib import Path
from typing import Any

from officeval_dcera.agents import (
    EXEC_TOOL,
    IMAGE_EXTS,
    ArmRunResult,
    _attach_images_content,
    _extract_tool_code,
    _render_candidate_visuals,
    build_sandbox_env_note,
)
from officeval_dcera.llm_client import LLMCallReceipt, MultimodalLLMClient
from officeval_dcera.sandbox import DEFAULT_IMAGE, OfficeSandbox, validate_ooxml_integrity


PLAN_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_execution_plan",
        "description": "Decompose the Office deliverable task into 1 to 3 clear, non-overlapping subtasks for parallel execution workers.",
        "parameters": {
            "type": "object",
            "properties": {
                "overall_goal": {"type": "string"},
                "subtasks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "subtask_id": {"type": "string"},
                            "goal": {"type": "string"},
                            "target_files": {"type": "array", "items": {"type": "string"}},
                            "instructions": {"type": "string"},
                        },
                        "required": ["subtask_id", "goal", "instructions"],
                    },
                },
            },
            "required": ["overall_goal", "subtasks"],
        },
    },
}

CRITIQUE_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_critique",
        "description": "Evaluate the current deliverable draft and emit either approval or concrete revision instructions.",
        "parameters": {
            "type": "object",
            "properties": {
                "passed": {
                    "type": "boolean",
                    "description": "True only if every user requirement appears complete, accurate, well-formatted, and visually clean.",
                },
                "feedback": {"type": "string"},
                "concrete_fixes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific, actionable fixes the Actor must make if passed=false.",
                },
            },
            "required": ["passed", "feedback", "concrete_fixes"],
        },
    },
}

PICK_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_best_of_pick",
        "description": "Select the higher-quality candidate between Candidate 1 and Candidate 2.",
        "parameters": {
            "type": "object",
            "properties": {
                "winner": {"type": "string", "enum": ["1", "2"]},
                "reason": {"type": "string"},
            },
            "required": ["winner", "reason"],
        },
    },
}


def _parse_tool_args(msg: dict[str, Any] | None, expected_name: str) -> dict[str, Any] | None:
    if not msg:
        return None
    for call in msg.get("tool_calls") or []:
        fn = call.get("function") or {}
        if fn.get("name") == expected_name or not expected_name:
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return None
    return None


def normalize_plan_payload(
    raw_plan: dict[str, Any] | None,
    instruction: str,
    *,
    max_subtasks: int = 3,
) -> dict[str, Any]:
    """Clamp planner output to 1..max_subtasks valid subtask specs with clean fallback."""
    overall = str((raw_plan or {}).get("overall_goal") or instruction[:240]).strip()
    raw_subs = (raw_plan or {}).get("subtasks") if isinstance(raw_plan, dict) else None
    subtasks: list[dict[str, Any]] = []
    if isinstance(raw_subs, list):
        for idx, item in enumerate(raw_subs):
            if len(subtasks) >= max_subtasks:
                break
            if not isinstance(item, dict):
                continue
            sid = str(item.get("subtask_id") or f"subtask_{idx + 1}").strip() or f"subtask_{idx + 1}"
            goal = str(item.get("goal") or "").strip()
            instr = str(item.get("instructions") or goal).strip()
            if not goal and not instr:
                continue
            targets = [str(t).strip() for t in (item.get("target_files") or []) if str(t).strip()]
            subtasks.append({
                "subtask_id": sid,
                "goal": goal or instr[:140],
                "target_files": targets,
                "instructions": instr or goal,
            })
    if not subtasks:
        subtasks = [{
            "subtask_id": "subtask_1",
            "goal": "Complete all requested Office deliverable(s)",
            "target_files": [],
            "instructions": instruction,
        }]
    return {"overall_goal": overall, "subtasks": subtasks}


def normalize_critique_payload(raw_crit: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize Critic tool arguments safely even on malformed outputs."""
    if not isinstance(raw_crit, dict):
        return {"passed": False, "feedback": "Critique output could not be parsed.", "concrete_fixes": ["Verify all user requirements against /input and fix any missing details."]}
    passed = bool(raw_crit.get("passed", False))
    feedback = str(raw_crit.get("feedback") or "").strip()
    fixes_raw = raw_crit.get("concrete_fixes")
    fixes = [str(f).strip() for f in fixes_raw if str(f).strip()] if isinstance(fixes_raw, list) else []
    if not passed and not fixes and feedback:
        fixes = [feedback[:300]]
    return {"passed": passed, "feedback": feedback, "concrete_fixes": fixes}


def _describe_dir_files(dir_path: Path) -> list[dict[str, Any]]:
    if not dir_path.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(dir_path.iterdir()):
        if p.is_file() and not p.is_symlink():
            out.append({"name": p.name, "bytes": p.stat().st_size})
    return out


def _copy_valid_deliverables(src_dir: Path, dst_dir: Path) -> dict[str, str]:
    dst_dir.mkdir(parents=True, exist_ok=True)
    for p in list(dst_dir.iterdir()):
        if p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
    copied: dict[str, str] = {}
    if not src_dir.is_dir():
        return copied
    from officeval_dcera.sandbox import ALLOWED_DELIVERY_EXTS, sha256_file

    for p in sorted(src_dir.iterdir()):
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in ALLOWED_DELIVERY_EXTS:
            shutil.copyfile(p, dst_dir / p.name)
            copied[p.name] = sha256_file(dst_dir / p.name)
    return copied


def _usage_from_receipts(receipts: list[LLMCallReceipt]) -> tuple[int, int, int, int]:
    return (
        sum(r.total_tokens for r in receipts),
        sum(r.prompt_tokens for r in receipts),
        sum(r.completion_tokens for r in receipts),
        sum(r.elapsed_ms for r in receipts),
    )


def _run_neutral_worker_loop(
    *,
    role_label: str,
    worker_goal: str,
    instruction: str,
    input_dir: Path,
    input_images: list[Path],
    work_dir: Path,
    client: MultimodalLLMClient,
    max_turns: int,
    image: str,
    temperature: float = 0.0,
) -> dict[str, Any]:
    """Neutral isolated sandbox worker loop shared fairly across classic baselines."""
    work_dir.mkdir(parents=True, exist_ok=True)
    cand_dir = work_dir / "candidate"
    steps: list[dict[str, Any]] = []
    env_note = build_sandbox_env_note(image)

    sys_prompt = (
        f"You are an autonomous Office deliverable agent ({role_label}) working inside an isolated sandbox.\n"
        f"ASSIGNMENT:\n{worker_goal}\n\n"
        + env_note
        + "\nInspect /input, write complete and accurate deliverable file(s) into /out, "
        "verify saved outputs and any rendered previews against every instruction requirement, "
        "and only set done=true once verified."
    )

    with OfficeSandbox(input_dir=input_dir, work_root=work_dir / "sb", image=image) as sb:
        inv = sb.quick_inventory()
        user_msg = (
            f"User Task Instruction:\n{instruction}\n\n"
            f"Pre-computed /input File Inventory:\n{inv}\n\n"
            "Complete the assigned work now and save valid deliverable file(s) into /out."
        )
        labeled_inputs = [(f"Reference Input: {p.name}", p) for p in input_images[:3]]
        history: list[dict[str, Any]] = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": _attach_images_content(user_msg, labeled_inputs, max_images=3)},
        ]

        calls = 0
        rendered_once = False
        for turn in range(max_turns):
            calls += 1
            msg, rec = client.chat(
                role=f"{role_label}_t{turn + 1}",
                messages=history,
                tools=[EXEC_TOOL],
                tool_choice={"type": "function", "function": {"name": "execute_python"}},
                temperature=temperature,
            )
            code, done_flag, prose = _extract_tool_code(msg)
            if not code:
                steps.append({"role": role_label, "turn": turn + 1, "error": rec.error or "no_code"})
                if calls < max_turns:
                    history.append({"role": "user", "content": "Invoke execute_python with valid Python code."})
                continue

            res = sb.exec_python(code)
            steps.append({
                "role": role_label,
                "turn": turn + 1,
                "rc": res.returncode,
                "done_flag": done_flag,
                "out_files": list(res.out_files.keys()),
                "integrity_issues": res.integrity,
            })
            cid = f"{role_label}_{turn + 1}"
            history.append({
                "role": "assistant",
                "content": prose or None,
                "tool_calls": [{
                    "id": cid,
                    "type": "function",
                    "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})},
                }],
            })
            history.append({
                "role": "tool",
                "tool_call_id": cid,
                "content": (
                    f"Exit={res.returncode}\n"
                    f"Files={list(res.out_files.keys())}\n"
                    f"Integrity={res.integrity}\n"
                    f"{res.output[:5000]}"
                ),
            })

            if res.out_files and not res.integrity and done_flag and turn >= 1:
                break

            left = max_turns - calls
            if left <= 0:
                break

            render_imgs: list[tuple[str, Path]] = []
            if res.out_files and not res.integrity and not rendered_once:
                raw_pngs = _render_candidate_visuals(sb, res.out_files, f"{role_label}_preview", max_total_pngs=3)
                render_imgs = [(f"Rendered Output ({role_label}): {p.parent.name}/{p.name}", p) for p in raw_pngs]
                rendered_once = True

            if res.integrity:
                nudge = f"Fix OOXML integrity errors ({res.integrity}) now ({left} calls left)."
            elif not res.out_files:
                if left <= 2:
                    nudge = f"URGENT: Only {left} call(s) left and /out is STILL EMPTY. Write complete deliverable file(s) into /out NOW!"
                else:
                    nudge = f"/out is still empty ({left} calls left). Produce the required file(s) in /out."
            else:
                nudge = (
                    f"Files currently in /out: {list(res.out_files.keys())}. {left} call(s) left. "
                    "Inspect saved values and any attached visual renders against all task instructions, "
                    "fix any remaining issue, or set done=true if complete."
                )
            history.append({"role": "user", "content": _attach_images_content(nudge, render_imgs, max_images=3)})

        files = sb.snapshot_out(cand_dir)
        integrity: dict[str, list[str]] = {}
        for fname in files:
            ok, issues = validate_ooxml_integrity(cand_dir / fname)
            if not ok:
                integrity[fname] = issues

    return {
        "files": files,
        "cand_dir": cand_dir,
        "integrity": integrity,
        "calls": calls,
        "steps": steps,
        "receipts": list(client.receipts),
    }


def run_plan_and_execute(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    client: MultimodalLLMClient,
    max_calls: int = 20,
    image: str = DEFAULT_IMAGE,
) -> ArmRunResult:
    """Baseline 1: Plan-and-Execute / Orchestrator-Workers architecture.

    1. Planner decomposes task into 1..3 subtasks (`submit_execution_plan`).
    2. Independent subtask Workers execute in isolated sandboxes (parallel when >=2 subtasks).
    3. Synthesizer integrates staged subtask outputs (`/out/_staging/<subtask_id>/...`)
       into cohesive final deliverables in `/out`.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"
    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]

    all_receipts: list[LLMCallReceipt] = []
    steps: list[dict[str, Any]] = []
    calls_used = 0

    with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_inv", image=image) as inv_sb:
        inv = inv_sb.quick_inventory()

    planner_prompt = (
        "You are the Orchestrator Planner in a Plan-and-Execute multi-agent system.\n"
        "Analyze the user task and /input inventory, then decompose the work into 1 to 3 "
        "clear, non-overlapping subtasks that isolated Execution Workers can run in parallel. "
        "If the task produces a single tightly coupled file or takes <=2 logical modules, use 1-2 subtasks "
        "(e.g., data computation vs slide/document assembly, or independent output files). Do not exceed 3 subtasks.\n"
        "Call `submit_execution_plan` now."
    )
    planner_user = f"User Task Instruction:\n{instruction}\n\n/input Inventory:\n{inv}"
    labeled_inputs = [(f"Reference Input: {p.name}", p) for p in input_images[:3]]
    p_client = MultimodalLLMClient(client.cfg)
    calls_used += 1
    p_msg, p_rec = p_client.chat(
        role="planner",
        messages=[
            {"role": "system", "content": planner_prompt},
            {"role": "user", "content": _attach_images_content(planner_user, labeled_inputs, max_images=3)},
        ],
        tools=[PLAN_TOOL],
        tool_choice={"type": "function", "function": {"name": "submit_execution_plan"}},
    )
    all_receipts.extend(p_client.receipts)
    raw_plan = _parse_tool_args(p_msg, "submit_execution_plan")
    plan = normalize_plan_payload(raw_plan, instruction, max_subtasks=3)
    steps.append({"stage": "planner", "plan": plan, "error": p_rec.error})

    subtasks = plan["subtasks"]
    num_sub = len(subtasks)
    synth_reserve = 2 if max_calls >= 6 else max(0, max_calls - calls_used - num_sub)
    worker_budget_total = max(num_sub, max_calls - calls_used - synth_reserve)
    if num_sub > worker_budget_total:
        subtasks = subtasks[: max(1, worker_budget_total)]
        num_sub = len(subtasks)

    base_turns = max(1, worker_budget_total // num_sub)
    rem = max(0, worker_budget_total - base_turns * num_sub)

    worker_outputs: list[dict[str, Any]] = []
    lock = threading.Lock()

    def _exec_subtask(idx: int, sub: dict[str, Any], turns: int) -> dict[str, Any]:
        w_client = MultimodalLLMClient(client.cfg)
        goal = (
            f"Subtask ID: {sub['subtask_id']}\n"
            f"Overall Plan Goal: {plan['overall_goal']}\n"
            f"Your Subtask Goal: {sub['goal']}\n"
            f"Target Files: {sub['target_files'] or ['any relevant output']}\n"
            f"Detailed Subtask Instructions:\n{sub['instructions']}\n"
            "Save your subtask deliverable(s) to /out so the Synthesizer can assemble final deliverables."
        )
        res = _run_neutral_worker_loop(
            role_label=f"exec_{sub['subtask_id']}",
            worker_goal=goal,
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            work_dir=run_dir / f"subtask_{idx + 1}_{sub['subtask_id']}",
            client=w_client,
            max_turns=turns,
            image=image,
        )
        res["subtask_id"] = sub["subtask_id"]
        with lock:
            all_receipts.extend(res["receipts"])
            steps.extend(res["steps"])
        return res

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, num_sub)) as pool:
        futs = [
            pool.submit(_exec_subtask, i, sub, base_turns + (1 if i < rem else 0))
            for i, sub in enumerate(subtasks)
        ]
        for fut in futs:
            res = fut.result()
            worker_outputs.append(res)
            calls_used += res["calls"]

    # Stage 3: Synthesizer merges /out/_staging/<subtask_id>/... into clean top-level /out deliverables.
    synth_turns = min(6, max(0, max_calls - calls_used))
    final_files: dict[str, str] = {}
    if synth_turns > 0:
        s_client = MultimodalLLMClient(client.cfg)
        env_note = build_sandbox_env_note(image)
        with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb_synth", image=image) as s_sb:
            staged_summary: list[dict[str, Any]] = []
            staging_root = s_sb.out_dir / "_staging"
            staging_root.mkdir(parents=True, exist_ok=True)
            for w_res in worker_outputs:
                sid = str(w_res["subtask_id"])
                sub_stage = staging_root / sid
                sub_stage.mkdir(parents=True, exist_ok=True)
                cand_dir: Path = w_res["cand_dir"]
                copied_names: list[str] = []
                if cand_dir.is_dir():
                    for p in sorted(cand_dir.iterdir()):
                        if p.is_file():
                            shutil.copyfile(p, sub_stage / p.name)
                            copied_names.append(p.name)
                staged_summary.append({
                    "subtask_id": sid,
                    "files": copied_names,
                    "integrity_issues": w_res["integrity"],
                })

            synth_sys = (
                "You are the Synthesizer Agent in a Plan-and-Execute multi-agent system.\n"
                + env_note
                + "\nSubtask outputs from isolated workers are mounted inside `/out/_staging/<subtask_id>/...`.\n"
                "(Note: directories inside /out like `_staging` are ignored on final delivery; only top-level "
                "valid files directly inside `/out/<filename>` are submitted.)\n"
                "Your job: inspect `/input` and `/out/_staging/*/*`, combine/verify/polish all subtask results "
                "into the exact final deliverable file(s) directly inside `/out/`, fix any conflicts or broken formatting, "
                "and verify OOXML integrity + rendered visual appearance."
            )
            synth_user = (
                f"User Task Instruction:\n{instruction}\n\n"
                f"Execution Plan:\n{json.dumps(plan, ensure_ascii=False)}\n\n"
                f"Staged Worker Outputs:\n{json.dumps(staged_summary, ensure_ascii=False)}\n\n"
                "Assemble and verify the complete final deliverable(s) directly in /out/."
            )
            s_history: list[dict[str, Any]] = [
                {"role": "system", "content": synth_sys},
                {"role": "user", "content": _attach_images_content(synth_user, labeled_inputs, max_images=3)},
            ]
            rendered_once = False
            for turn in range(synth_turns):
                if calls_used >= max_calls:
                    break
                calls_used += 1
                s_msg, s_rec = s_client.chat(
                    role=f"synthesizer_t{turn + 1}",
                    messages=s_history,
                    tools=[EXEC_TOOL],
                    tool_choice={"type": "function", "function": {"name": "execute_python"}},
                )
                code, done_flag, prose = _extract_tool_code(s_msg)
                if not code:
                    steps.append({"stage": "synthesizer", "turn": turn + 1, "error": s_rec.error or "no_code"})
                    if calls_used < max_calls:
                        s_history.append({"role": "user", "content": "Invoke execute_python with valid Python code."})
                    continue
                res = s_sb.exec_python(code)
                steps.append({
                    "stage": "synthesizer",
                    "turn": turn + 1,
                    "rc": res.returncode,
                    "done_flag": done_flag,
                    "out_files": list(res.out_files.keys()),
                    "integrity_issues": res.integrity,
                })
                cid = f"synth_{turn + 1}"
                s_history.append({
                    "role": "assistant",
                    "content": prose or None,
                    "tool_calls": [{
                        "id": cid,
                        "type": "function",
                        "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})},
                    }],
                })
                s_history.append({
                    "role": "tool",
                    "tool_call_id": cid,
                    "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\nIntegrity={res.integrity}\n{res.output[:5000]}",
                })
                if res.out_files and not res.integrity and done_flag:
                    break
                left = max_calls - calls_used
                if left <= 0:
                    break
                render_imgs: list[tuple[str, Path]] = []
                if res.out_files and not res.integrity and not rendered_once:
                    raw_pngs = _render_candidate_visuals(s_sb, res.out_files, "synth_preview", max_total_pngs=3)
                    render_imgs = [(f"Synthesized Output: {p.parent.name}/{p.name}", p) for p in raw_pngs]
                    rendered_once = True
                nudge = (
                    f"Fix OOXML integrity errors ({res.integrity}) now ({left} calls left)."
                    if res.integrity
                    else (
                        f"Top-level /out is still empty ({left} calls left). Write final merged deliverables directly to /out/<filename>."
                        if not res.out_files
                        else f"Files in /out: {list(res.out_files.keys())}. {left} calls left. Verify completeness and visuals or set done=true."
                    )
                )
                s_history.append({"role": "user", "content": _attach_images_content(nudge, render_imgs, max_images=3)})

            final_files = s_sb.snapshot_out(delivery_dir)
        all_receipts.extend(s_client.receipts)

    if not final_files:
        # Fallback: copy non-empty subtask files if Synthesizer left /out empty
        fallback_dir = run_dir / "_fallback_merge"
        fallback_dir.mkdir(parents=True, exist_ok=True)
        for w_res in worker_outputs:
            cdir = w_res["cand_dir"]
            if cdir.is_dir():
                for p in sorted(cdir.iterdir()):
                    if p.is_file():
                        shutil.copyfile(p, fallback_dir / p.name)
        final_files = _copy_valid_deliverables(fallback_dir, delivery_dir)

    client.receipts.extend(all_receipts)
    tot, prm, cmp_, ms = _usage_from_receipts(all_receipts)
    return ArmRunResult(
        task_id=task_id,
        arm="plan_exec",
        model=client.cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        routing={"architecture": "plan_and_execute", "plan": plan},
        steps=steps,
    )


def run_actor_critic(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    client: MultimodalLLMClient,
    max_calls: int = 20,
    image: str = DEFAULT_IMAGE,
) -> ArmRunResult:
    """Baseline 2: Sequential Actor-Critic / Reflexion loop.

    Actor drafts inside a persistent sandbox; Critic inspects /input inventory,
    /out structural overview, and rendered PNGs to issue structured feedback
    (`submit_critique`); Actor iteratively revises (up to 3 Actor-Critic rounds).
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"
    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]
    labeled_inputs = [(f"Reference Input: {p.name}", p) for p in input_images[:3]]
    env_note = build_sandbox_env_note(image)

    steps: list[dict[str, Any]] = []
    critique_history: list[dict[str, Any]] = []
    calls_used = 0

    actor_sys = (
        "You are the Actor Agent in an Actor-Critic (Reflexion) loop.\n"
        + env_note
        + "\nProduce complete, accurate deliverables in /out. When the Critic returns "
        "concrete fixes, revise /out carefully without breaking previously working elements."
    )

    with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "sb", image=image) as sb:
        inv = sb.quick_inventory()
        actor_history: list[dict[str, Any]] = [
            {"role": "system", "content": actor_sys},
            {
                "role": "user",
                "content": _attach_images_content(
                    f"User Task Instruction:\n{instruction}\n\n/input Inventory:\n{inv}\n\n"
                    "Produce an initial complete deliverable in /out.",
                    labeled_inputs,
                    max_images=3,
                ),
            },
        ]

        turn_counter = 0
        for ac_round in range(3):
            if calls_used >= max_calls:
                break
            actor_budget = (
                min(8, max_calls - calls_used - (1 if max_calls - calls_used > 2 else 0))
                if ac_round == 0
                else min(4, max_calls - calls_used)
            )
            actor_budget = max(1, actor_budget)

            rendered_in_phase = False
            for phase_idx in range(actor_budget):
                if calls_used >= max_calls:
                    break
                calls_used += 1
                turn_counter += 1
                msg, rec = client.chat(
                    role=f"actor_r{ac_round + 1}_t{turn_counter}",
                    messages=actor_history,
                    tools=[EXEC_TOOL],
                    tool_choice={"type": "function", "function": {"name": "execute_python"}},
                )
                code, done_flag, prose = _extract_tool_code(msg)
                if not code:
                    steps.append({"round": ac_round + 1, "role": "actor", "error": rec.error or "no_code"})
                    if phase_idx < actor_budget - 1 and calls_used < max_calls:
                        actor_history.append({"role": "user", "content": "Invoke execute_python with valid Python code."})
                    continue

                res = sb.exec_python(code)
                steps.append({
                    "round": ac_round + 1,
                    "role": "actor",
                    "turn": turn_counter,
                    "rc": res.returncode,
                    "done_flag": done_flag,
                    "out_files": list(res.out_files.keys()),
                    "integrity_issues": res.integrity,
                })
                cid = f"actor_{turn_counter}"
                actor_history.append({
                    "role": "assistant",
                    "content": prose or None,
                    "tool_calls": [{
                        "id": cid,
                        "type": "function",
                        "function": {"name": "execute_python", "arguments": json.dumps({"code": code, "done": done_flag})},
                    }],
                })
                actor_history.append({
                    "role": "tool",
                    "tool_call_id": cid,
                    "content": f"Exit={res.returncode}\nFiles={list(res.out_files.keys())}\nIntegrity={res.integrity}\n{res.output[:5000]}",
                })
                if res.out_files and not res.integrity and done_flag and turn_counter >= 2:
                    break

                phase_left = actor_budget - phase_idx - 1
                total_left = max_calls - calls_used
                if phase_left <= 0 or total_left <= 0:
                    break

                render_imgs: list[tuple[str, Path]] = []
                if res.out_files and not res.integrity and not rendered_in_phase:
                    raw_pngs = _render_candidate_visuals(sb, res.out_files, f"actor_r{ac_round + 1}", max_total_pngs=3)
                    render_imgs = [(f"Actor Output Round {ac_round + 1}: {p.name}", p) for p in raw_pngs]
                    rendered_in_phase = True

                if res.integrity:
                    nudge = f"Fix OOXML integrity errors ({res.integrity}) immediately ({phase_left} turn(s) left before Critic review)."
                elif not res.out_files:
                    if phase_left <= 2:
                        nudge = (
                            f"URGENT DEADLINE: Only {phase_left} turn(s) left before Critic review and /out is STILL EMPTY! "
                            "Stop pure exploration immediately and write your complete deliverable file(s) into /out IN THIS VERY TURN!"
                        )
                    else:
                        nudge = f"/out is still empty ({phase_left} turn(s) left before Critic review). Write the requested deliverable(s) into /out promptly."
                else:
                    nudge = (
                        f"Files in /out: {list(res.out_files.keys())}. {phase_left} turn(s) left before Critic review. "
                        "Inspect saved outputs and any rendered previews, fix any issues, or set done=true when ready for Critic review."
                    )
                actor_history.append({"role": "user", "content": _attach_images_content(nudge, render_imgs, max_images=3)})

            # Critic phase (1 LLM call if budget remains)
            cur_files, cur_integrity = sb.scan_out()
            if calls_used >= max_calls or ac_round == 2:
                break

            out_inv = sb.quick_inventory()
            crit_pngs = _render_candidate_visuals(sb, cur_files, f"critic_r{ac_round + 1}", max_total_pngs=3) if (cur_files and not cur_integrity) else []
            crit_imgs = labeled_inputs[:2] + [(f"Actor Draft Round {ac_round + 1}: {p.parent.name}/{p.name}", p) for p in crit_pngs]
            critic_sys = (
                "You are the Critic Agent in a Reflexion / Actor-Critic loop.\n"
                "Critically review the Actor's current deliverables in /out against EVERY detail of the "
                "user instruction and reference inputs. Spot missing content, wrong calculations/formulas, "
                "dropped original elements, formatting defects, or visual overlap/clipping.\n"
                "Call `submit_critique` with passed=true ONLY if everything is complete and clean; otherwise set "
                "passed=false and list concrete actionable fixes."
            )
            critic_user = (
                f"User Task Instruction:\n{instruction}\n\n"
                f"Current Sandbox Inventory:\n{out_inv}\n"
                f"Current /out Integrity Issues: {json.dumps(cur_integrity, ensure_ascii=False)}\n"
                f"Round: {ac_round + 1}/3"
            )
            calls_used += 1
            c_msg, c_rec = client.chat(
                role=f"critic_r{ac_round + 1}",
                messages=[
                    {"role": "system", "content": critic_sys},
                    {"role": "user", "content": _attach_images_content(critic_user, crit_imgs, max_images=4)},
                ],
                tools=[CRITIQUE_TOOL],
                tool_choice={"type": "function", "function": {"name": "submit_critique"}},
            )
            crit = normalize_critique_payload(_parse_tool_args(c_msg, "submit_critique"))
            critique_history.append({"round": ac_round + 1, **crit, "error": c_rec.error})
            steps.append({"round": ac_round + 1, "role": "critic", **crit})

            if crit["passed"] and cur_files and not cur_integrity:
                break

            if calls_used < max_calls:
                fixes_text = "\n".join(f"- {fx}" for fx in crit["concrete_fixes"]) or "- Address all gaps identified in Critic feedback."
                actor_history.append({
                    "role": "user",
                    "content": (
                        f"CRITIC FEEDBACK (Round {ac_round + 1}, passed=false):\n{crit['feedback']}\n\n"
                        f"CONCRETE FIXES REQUIRED:\n{fixes_text}\n\n"
                        "Revise the deliverables in /out to resolve all points cleanly and verify before finishing."
                    ),
                })

        final_files = sb.snapshot_out(delivery_dir)

    tot, prm, cmp_, ms = _usage_from_receipts(client.receipts)
    return ArmRunResult(
        task_id=task_id,
        arm="actor_critic",
        model=client.cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        routing={"architecture": "actor_critic_reflexion"},
        audit_verdict={"critiques": critique_history},
        steps=steps,
    )


def run_homogeneous_bon(
    *,
    task_id: str,
    instruction: str,
    input_dir: Path,
    run_dir: Path,
    client: MultimodalLLMClient,
    max_calls: int = 20,
    image: str = DEFAULT_IMAGE,
) -> ArmRunResult:
    """Baseline 3: Homogeneous Best-of-2 + Plain Visual Judge.

    Zero-heterogeneity ablation baseline: two parallel workers use the exact same
    neutral prompt (temperature=0.3 for canonical BoN sampling diversity). A plain
    multimodal Visual Judge picks Candidate 1 vs Candidate 2 without Deep OOXML
    Semantic Diff, Dual Deliverable Contracts, executable probes, or monotonic polish.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    delivery_dir = run_dir / "delivery"
    input_files = sorted(p for p in input_dir.iterdir() if p.is_file() and not p.is_symlink())
    input_images = [p for p in input_files if p.suffix.lower() in IMAGE_EXTS]
    labeled_inputs = [(f"Reference Input: {p.name}", p) for p in input_images[:2]]

    judge_reserve = 1 if max_calls >= 5 else 0
    per_worker = max(1, (max_calls - judge_reserve) // 2)

    shared_goal = (
        "Solve the user's Office task completely, accurately, and cleanly from /input into /out. "
        "Preserve all required existing document structure and inspect rendered outputs carefully."
    )

    all_receipts: list[LLMCallReceipt] = []
    steps: list[dict[str, Any]] = []
    lock = threading.Lock()

    def _run_cand(idx: int) -> dict[str, Any]:
        w_client = MultimodalLLMClient(client.cfg)
        res = _run_neutral_worker_loop(
            role_label=f"bon_w{idx}",
            worker_goal=shared_goal,
            instruction=instruction,
            input_dir=input_dir,
            input_images=input_images,
            work_dir=run_dir / f"cand_{idx}",
            client=w_client,
            max_turns=per_worker,
            image=image,
            temperature=0.3,
        )
        with lock:
            all_receipts.extend(res["receipts"])
            steps.extend(res["steps"])
        return res

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_run_cand, 1)
        f2 = pool.submit(_run_cand, 2)
        c1 = f1.result()
        c2 = f2.result()

    calls_used = c1["calls"] + c2["calls"]
    valid_1 = bool(c1["files"]) and not c1["integrity"]
    valid_2 = bool(c2["files"]) and not c2["integrity"]

    winner_idx = "1"
    judge_info: dict[str, Any] = {"method": "plain_visual_judge"}

    if valid_1 and not valid_2:
        winner_idx = "1"
        judge_info["reason"] = "cand_1_valid_cand_2_invalid_or_empty"
    elif valid_2 and not valid_1:
        winner_idx = "2"
        judge_info["reason"] = "cand_2_valid_cand_1_invalid_or_empty"
    elif c1["files"] and c2["files"] and calls_used < max_calls:
        # Render visuals from both candidates inside read-only sandboxes for plain visual judgment
        imgs_1: list[tuple[str, Path]] = []
        imgs_2: list[tuple[str, Path]] = []
        with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "j_render_1", image=image, read_only_out=c1["cand_dir"]) as sb1:
            pngs_1 = _render_candidate_visuals(sb1, c1["files"], "judge_c1", max_total_pngs=2)
            imgs_1 = [(f"Candidate 1 Render: {p.parent.name}/{p.name}", p) for p in pngs_1]
        with OfficeSandbox(input_dir=input_dir, work_root=run_dir / "j_render_2", image=image, read_only_out=c2["cand_dir"]) as sb2:
            pngs_2 = _render_candidate_visuals(sb2, c2["files"], "judge_c2", max_total_pngs=2)
            imgs_2 = [(f"Candidate 2 Render: {p.parent.name}/{p.name}", p) for p in pngs_2]

        j_client = MultimodalLLMClient(client.cfg)
        judge_sys = (
            "You are a Visual Pairwise Judge comparing two independent candidate solutions "
            "(Candidate 1 vs Candidate 2) produced for the same Office task.\n"
            "Inspect the candidate file summaries and rendered page previews against the task instruction, "
            "then call `submit_best_of_pick` with winner='1' or '2'."
        )
        judge_user = (
            f"User Task Instruction:\n{instruction}\n\n"
            f"Candidate 1 Files: {json.dumps(_describe_dir_files(c1['cand_dir']), ensure_ascii=False)}\n"
            f"Candidate 1 Integrity: {json.dumps(c1['integrity'], ensure_ascii=False)}\n"
            f"Candidate 2 Files: {json.dumps(_describe_dir_files(c2['cand_dir']), ensure_ascii=False)}\n"
            f"Candidate 2 Integrity: {json.dumps(c2['integrity'], ensure_ascii=False)}\n\n"
            "Pick the stronger candidate now."
        )
        calls_used += 1
        j_msg, j_rec = j_client.chat(
            role="plain_visual_judge",
            messages=[
                {"role": "system", "content": judge_sys},
                {"role": "user", "content": _attach_images_content(judge_user, labeled_inputs[:1] + imgs_1 + imgs_2, max_images=5)},
            ],
            tools=[PICK_TOOL],
            tool_choice={"type": "function", "function": {"name": "submit_best_of_pick"}},
        )
        all_receipts.extend(j_client.receipts)
        j_args = _parse_tool_args(j_msg, "submit_best_of_pick") or {}
        picked = str(j_args.get("winner") or "1").strip()
        winner_idx = picked if picked in {"1", "2"} else "1"
        judge_info["reason"] = str(j_args.get("reason") or j_rec.error or "plain_visual_pick")
        steps.append({"role": "plain_visual_judge", "winner": winner_idx, "reason": judge_info["reason"]})
    else:
        winner_idx = "1" if c1["files"] else ("2" if c2["files"] else "1")
        judge_info["reason"] = "fallback_without_judge_call"

    judge_info["winner"] = winner_idx
    winner_cand = c1 if winner_idx == "1" else c2
    final_files = _copy_valid_deliverables(winner_cand["cand_dir"], delivery_dir)

    client.receipts.extend(all_receipts)
    tot, prm, cmp_, ms = _usage_from_receipts(all_receipts)
    return ArmRunResult(
        task_id=task_id,
        arm="homo_bon",
        model=client.cfg.model,
        status="submitted" if final_files else "no_submission",
        files=final_files,
        calls_used=calls_used,
        max_calls=max_calls,
        total_tokens=tot,
        prompt_tokens=prm,
        completion_tokens=cmp_,
        elapsed_ms=ms,
        routing={"architecture": "homogeneous_bon_visual_judge", "judge": judge_info},
        steps=steps,
    )
