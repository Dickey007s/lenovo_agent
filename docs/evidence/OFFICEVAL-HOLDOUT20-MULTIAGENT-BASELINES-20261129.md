# OmegaUse-OfficeVal `HOLDOUT20` Classic Multi-Agent Baselines vs `C-MAV v2.1` + Zero-Param Invariant Gate

- **Date**: 2026-11-29
- **Benchmark Split**: Unseen `HOLDOUT20` (`n = 20`, balanced across all 7 domains and 3 labor buckets: `<=1h` n=2, `1-2h` n=6, `>2h` n=12; mean labor `2.72h`, max `8.35h`; strictly disjoint from `FIX20` tuning set).
- **Model Lock Audit**: `models_observed = ["deepseek-v4.1-flash"]` (`model_lock_verified = true`, 60/60 new baseline runs audited via per-call `receipts`, zero fallback or secondary models).
- **Identical Experimental Conditions**: `deepseek-v4.1-flash`, `thinking=enabled`, shared container sandbox `officeval-lab:noble-v2`, budget cap `max_calls = 20`, official deterministic black-box Windows Office COM verifier (`grade_new`).
- **Artifacts**:
  - Baseline implementations: `scripts/experiments/officeval_dcera/baselines.py`
  - Runner integration: `scripts/experiments/officeval_dcera/runner.py`
  - Comparison aggregator: `scripts/experiments/officeval_dcera/compare_holdout20_baselines.py`
  - Unit tests: `tests/unit/test_officeval_baselines.py`
  - Raw summary JSON: `outputs/officeval-baselines-holdout20-20261129/comparison_summary.json`

---

## 1. Baseline Architectures Implemented (Fair, Zero-Cheat)

| Arm | Canonical Pattern | Mechanism | Excluded C-MAV Mechanisms |
| :--- | :--- | :--- | :--- |
| **`plan_exec@20`** | **Plan-and-Execute / Orchestrator-Workers** (LangGraph / Anthropic pattern) | Planner decomposes into `1..3` disjoint subtasks (`submit_execution_plan`); isolated Workers execute in separate sandboxes; Synthesizer merges `/out/_staging/<subtask_id>/...` into `/out`. | No preservation-vs-completeness dual contract, no Deep OOXML Semantic Diff, no executable probe judge, no monotonic replay gate. |
| **`actor_critic@20`** | **Sequential Actor-Critic / Reflexion** (Shinn et al. / Madaan Self-Refine) | Actor drafts/edits in persistent sandbox; multimodal Critic reviews structural inventory + rendered PNGs (`submit_critique`); up to 3 Actor-Critic rounds. | Single trajectory without heterogeneous Worker A/B exploration; no Deep OOXML Semantic Diff or non-regression replay gate. |
| **`homo_bon@20`** | **Homogeneous Best-of-2 + Plain Visual Judge** (Zero-heterogeneity ablation) | Two independent parallel Workers share the **exact same neutral prompt** (`temperature=0.3`); plain Visual Judge compares PNG renders + file list (`submit_best_of_pick`). | No Preservation-vs-Completeness dual specialization, no Grounding Specialist, no Deep OOXML Semantic Diff, no read-only Python probe, no polish gate. |

---

## 2. `HOLDOUT20` (`20/20`) Head-to-Head Leaderboard

> **Scoring Note on `plan_exec`**: All `actor_critic` (`20/20`), `homo_bon` (`20/20`), `Single v2` (`20/20`), `Worker A` (`20/20`), and `C-MAV v2.1` (`20/20`) runs produced `status="ok"` or `no_submission -> 0.0` grades. On `plan_exec`, 18/20 tasks parsed cleanly (`mean = 29.56`), while 2 tasks (`officeval_019` corrupted `.docx` missing `word/document.xml`; `officeval_046` split 2-slide PPTX into `page_1.pptx` + `page_2.pptx`) failed Dimension-1 structural verification (`dim1_pass=False, total_score=0`), yielding **`26.60`** across all 20 tasks.

| System / Policy | Multi Rate | Equal (`n=20`) | Δ vs Single | W / T / L | Labor-W | Price-W | Zero% | >50% | >80% | Tokens (20 tasks) | Rel. Cost vs Single | Mean Calls |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`plan_exec@20`** (Orchestrator-Workers) | 100% | **26.60** *(29.56 on 18/20 ok)* | `-14.41` | 5 / 4 / 11 | 22.85 | 19.27 | 35.0% | 25.0% | 5.0% | 4.69M | 1.11× | 18.95 |
| **`homo_bon@20`** (Homogeneous Bo2 + Visual Judge) | 100% | **30.61** | `-10.40` | 4 / 5 / 11 | 30.36 | 31.29 | 30.0% | 30.0% | 5.0% | 4.19M | 1.00× | 18.25 |
| **`actor_critic@20`** (Reflexion Loop) | 100% | **36.84** | `-4.17` | 4 / 3 / 13 | 29.52 | 25.73 | 30.0% | 35.0% | 10.0% | 5.19M | 1.23× | 15.65 |
| **`Single v2@14`** (Baseline Single Agent) | 0% | **41.01** | `0.00` | — | 37.02 | 37.48 | 20.0% | 40.0% | 10.0% | 4.21M | 1.00× | 12.80 |
| `Worker A` Only (8t, Preservation-First) | 0% | 42.06 | `+1.05` | 9 / 3 / 8 | 36.57 | 39.45 | 20.0% | 45.0% | 20.0% | 2.12M | 0.50× | 7.80 |
| **`C-MAV v2.1@20` (Always Multi, 3 core roles)** | 100% | **45.29** | **`+4.28`** | 10 / 2 / 8 | 42.96 | 40.76 | 10.0% | 40.0% | 15.0% | 4.59M | 1.09× | 18.75 |
| **`0-Param Gate [+F03]`** (`Invalid ∨ Alarm ∨ Exhausted`) | 55% | **46.02** | **`+5.00`** | 11 / 1 / 8 | 42.75 | 41.28 | **5.0%** | 45.0% | 15.0% | 3.44M | **0.82×** | 13.70 |
| **`0-Param Gate [F01\|F02]`** (`Invalid ∨ AnyAlarm`, ZERO weights) | **35%** | **48.52** | **`+7.51`** | **11 / 2 / 7** | **44.51** | **42.95** | **5.0%** | **50.0%** | **20.0%** | **2.96M** | **0.70×** | **11.55** |
| **`Post-Risk Strict` ($R_{\text{post}} \ge 0.50$)** | 40% | **48.52** | **`+7.51`** | 11 / 2 / 7 | 44.51 | 42.95 | 5.0% | 50.0% | 20.0% | 3.08M | 0.73× | 12.10 |
| `Oracle max(A,B)` (Diversity Ceiling) | 100% | 51.02 | `+10.01` | 12 / 2 / 6 | 45.98 | 45.22 | 5.0% | 50.0% | 20.0% | 4.59M | 1.09× | 18.75 |

---

## 3. Labor-Bucket & File-Type Breakdown (`HOLDOUT20`)

### By Human Labor Bucket (`<=1h`, `1-2h`, `>2h`)

| Method | `<=1h` (`n=2`) | `1-2h` (`n=6`) | **`>2h` Long Tasks (`n=12`)** | Delta vs `Single v2` on `>2h` |
| :--- | :---: | :---: | :---: | :---: |
| `plan_exec@20` | 35.61 | 20.73 | **28.04** | `-7.98` |
| `homo_bon@20` | 59.69 | 26.89 | **27.63** | `-8.39` |
| `actor_critic@20` | 36.52 | 41.48 | **34.57** | `-1.45` |
| `Single v2@14` | 48.70 | **48.44** | 36.02 | `0.00` |
| `Worker A` Only | **68.67** | 43.16 | 37.07 | `+1.05` |
| `C-MAV v2.1@20` | 45.94 | 43.23 | **46.22** | **`+10.20`** |
| **`0-Param Gate [F01\|F02]`** | **68.67** | 43.13 | **`47.85`** | **`+11.83`** |

### By Primary File Type

| Method | Word (`n=8`) | Excel (`n=5`) | Other / Multi-file (`n=6`) | PPT (`n=1`) |
| :--- | :---: | :---: | :---: | :---: |
| `plan_exec@20` | 16.42 | 30.52 | 40.60 | 4.55 |
| `homo_bon@20` | 18.83 | 26.35 | 47.78 | 43.18 |
| `actor_critic@20` | 35.37 | 43.41 | 36.83 | 15.91 |
| `Single v2@14` | 34.66 | 45.80 | 43.23 | 54.55 |
| `C-MAV v2.1@20` | **46.22** | **56.30** | 39.03 | 20.45 |
| **`0-Param Gate [F01\|F02]`** | 45.18 | 51.76 | **47.38** | **65.91** |

---

## 4. Key Diagnostic Takeaways & Why We Do Not Spawn 5+ Write Workers on 3h Tasks

1. **Why naive multi-agent (`plan_exec`, `actor_critic`, `homo_bon`) loses to `Single v2@14` (`26.60–36.84` vs `41.01`)**:
   - **`plan_exec` (`-14.41`, `Zero% = 35%`)**: Even on `>2h` tasks (`plan_exec_mean_subtasks_gt2h = 1.42`, overall `1.45`), OOXML files (`.docx`/`.xlsx`/`.pptx`) have tightly coupled global XML dependencies (styles, numbering, charts, sheet formulas, slide masters). Splitting into separate write sandboxes causes merge conflicts and missing structural pieces — e.g., on `officeval_046` (`8.35h`), the Planner split a 2-slide presentation into `page_1.pptx` + `page_2.pptx` (`dim1_pass=False, score=0`); on `officeval_012` / `018` / `036` / `081` / `098`, `plan_exec` scored `0.0`.
   - **`homo_bon` (`-10.40`, `Zero% = 30%`)**: Identical neutral prompts produce correlated errors, and a plain Visual Judge without Deep OOXML Semantic Diff & executable Python probes gets fooled by surface visuals — e.g., on `officeval_041` (`Excel`, `2.72h`), `Single=82.05` and `Worker A=79.49`, while `homo_bon=0.0`.
   - **`actor_critic` (`-4.17`, `1.23×` tokens)**: Rewriting a draft across ~3 rounds (`actor_critic_mean_rounds = 2.95`) without a Monotonic Replay Gate burns `5.19M` tokens (`+23%` over Single) and still suffers regressions or failures on hard multi-file tasks (`officeval_043=0.0`, `046=0.0`, `081=0.0`).
2. **Why `3 Core Roles` + `0-Param Invariant Gate` dominates even on `>2h` (3–8h) tasks (`47.85` @ `0.70×` tokens)**:
   - Long Office tasks (`>2h`, `n=12`) are long because of **high structural/formula/layout coupling and heavy content volume inside 1–2 files**, NOT because the deliverable can be sharded into 5 independent micro-services.
   - Having **2 complementary full-document writers** (`Worker A`: Preservation-First, `Worker B`: Completeness-First) gives full schema/style ownership with zero merge corruption while spanning the precision-vs-recall tradeoff, and **1 Deep OOXML Diff-Guided Pairwise Judge + Monotonic Gate** resolves disputes using exact structural invariants rather than surface screenshots.
   - With `0-Param Gate [F01|F02]`, `65%` of tasks converge directly on `Worker A` (`0` escalation), reserving full multi-agent verification (`Worker B + Judge`) strictly for the `35%` that trigger physical OOXML invariants — achieving **`48.52` (+11.68 over best classic baseline, +7.51 over Single)** at **`2.96M` tokens (cheaper than ALL 4 baselines)**.
