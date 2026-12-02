# Office Agent V0.2 — Active Handoff

> Historical Codex handoff logs (DR-0022 through DR-0087, Aug–Oct 2026) have been archived verbatim to `docs/archive/AGENTS-LEGACY-CODEX-HANDOFF.md` to keep active context clean. Read that archive before modifying legacy Demo 1, Demo 3, or FORTE-specific paths.

## Hard Constraints

1. **Model Lock (Mandatory)**: All LLM API calls in experiments and runtime MUST use **`deepseek-v4.1-flash`** exclusively. Never invoke or fall back to any other model.
2. **Epistemic Honesty & Zero Cheat**:
   - Never leak benchmark verifiers, rubrics, or task-ID special-casing into prompts or routing code.
   - Always report exact denominators (`FIX20`, `HOLDOUT20`, `REMAIN60`, `Full-100`), valid counts, token/latency cost, and identical-condition baselines (`deepseek-v4.1-flash` + `thinking=enabled` + `officeval-lab:noble-v2`).
   - Source code overrides docs; sync living docs and evidence files when product behavior changes.
3. **Runtime & Environment**:
   - Run OfficeVal benchmark runners (`scripts/experiments/officeval_dcera/*.py`) with host Miniforge `python` (requires WSL Docker `officeval-lab:noble-v2`, network to API, and Windows Office COM for grading).
   - Run unit tests and linting via `uv run pytest` and `uv run ruff`.
   - Never print `.env` secrets or modify proxy settings.

## Current Baseline (2026-11-27)

- **Core Algorithm**: `C-MAV v2.1` (Heterogeneous Preservation-First Worker A + Completeness-First Worker B + Zero-LLM Deep OOXML Semantic Diff & Diff-Guided Visual Pairwise Judge) + **Zero-Hyperparameter Invariant Escalation Gate** ($v(Y_A) \ge 1$ triggers Multi-Agent; $v(Y_A) = 0$ stays on Single Fast-Path).
- **Verified Full-100 Benchmark (`2026-11-27` / `2026-11-30`)**: `100/100` valid, `model_lock_verified=true` (`deepseek-v4.1-flash` only) — Classic Multi-Agent Baselines (`300/300` runs): `homo_bon@20 = 29.28 (-9.90)`, `plan_exec@20 = 31.94 (-7.25)`, `actor_critic@20 = 37.51 (-1.68 @ 1.24x)` vs `Single v2@14 = 39.18` vs `0-Param Invariant Gate (Invalid|Alarm, 31% Multi) = 42.41 (+3.23 @ 0.66x tokens)` vs `0-Param (+Exhausted, 49% Multi) = 42.47 (+3.28, LabW 39.29 @ 0.76x tokens)` vs `C-MAV v2.1@20 = 42.83 (+3.65)` vs `Post-Risk R_post>=0.50 = 42.96 (+3.77 @ 0.69x tokens)`; unseen `UNSEEN80`: `homo_bon 31.81 / plan_exec 32.21 / actor_critic 37.89 / Single 39.99 -> 43.25 (0-param @ 0.64x) / 44.07 (C-MAV) / 44.41 (Post-Risk)`. Evidence: `docs/evidence/OFFICEVAL-FULL100-CMAV-V21-20261127.md`, `docs/evidence/OFFICEVAL-FULL100-MULTIAGENT-BASELINES-20261129.md`, `outputs/officeval-baselines-full100-20261129/comparison_full100_summary.json`, `outputs/officeval-full100-gate-split-audit-20261129.json`.
- **Demo 2 Closed-Loop Integration Complete (`2026-11-28`)**: Zero-hyperparameter invariant gate (`services/api/app/application/post_risk_gate.py`, `invariant-gate.v1`) wired directly into live Demo 2 runtime escalation (`services/api/app/application/harness_runtime.py`, `escalation_gate="invariant_gate"`) and projected per meeting to-do in `apps/web/app/todo-batch.tsx` + `apps/web/app/harness-workbench.tsx`, keeping `TopologyAdmission` (`extra="forbid"`) untouched (`152` unit+acceptance tests + `ruff` + `tsc --noEmit` passing).
