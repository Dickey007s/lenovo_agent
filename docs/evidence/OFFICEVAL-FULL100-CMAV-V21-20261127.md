# OmegaUse-OfficeVal Full-100 Official Benchmark Evidence (`C-MAV v2.1` + Post-Risk Escalation Gate)

- **Date**: 2026-11-27
- **Model Lock Audit**: `models_observed = ["deepseek-v4.1-flash"]` (`model_lock_verified = true`, 100/100 tasks, zero fallback/other models)
- **Identical Experimental Conditions**: `deepseek-v4.1-flash`, `thinking=enabled`, shared upgraded sandbox `officeval-lab:noble-v2`, deterministic official `core.worker` / Windows Office COM verifier (zero LLM calls in grading), **100/100 valid (zero `NA`)**.
- **Raw Data Artifacts**:
  - Aggregated Full-100 JSON: `outputs/officeval-full100-summary-20261127.json`
  - `FIX20` (`n=20`): `outputs/officeval-cmav-v2-fix20-20261126/` (`v21_deepdiff_rejudge_summary.json`)
  - `HOLDOUT20` (`n=20`, unseen): `outputs/officeval-cmav-v21-holdout20-20261126/`
  - `REMAIN60` (`n=60`, unseen): `outputs/officeval-cmav-v21-remain60-20261127/`

---

## 1. Full-100 Official Leaderboard Comparison (`n = 100`)

| System / Policy | Multi Rate | Equal | Labor-W | Price-W | Time-W Sum (h) | Zero% | >50% | >80% | Tokens (100 tasks) | Rel. Cost |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Paper LLM #1 (`GLM-5.2`, arXiv:2607.27155v2) | — | 17.91 | — | — | — | — | — | — | — | — |
| Paper Human Baseline (best of 2–3 junior workers) | — | 27.79 | 23.43* | — | 54.45 | 29.0% | 21.0% | — | — | \$6.86/task |
| WorkFactory SOTA (`DeepSeek-V4.1-Flash`, Claude Code, 3 rollouts, arXiv:2610.37161) | — | 31.43 | — | — | — | — | — | — | — | — |
| **Our `Single v2@14`** (`deepseek-v4.1-flash` + `noble-v2`) | 0% | 39.18 | 37.58 | 39.52 | 87.33 | 21.0% | 35.0% | 15.0% | 20.94M | 1.00× |
| `Worker A` Only (8t, Preservation-First) | 0% | 38.40 | 32.77 | 33.78 | 76.15 | 28.0% | 36.0% | 14.0% | 10.30M | 0.49× |
| **`C-MAV v2.1@20` (Always Multi)** | 100% | **42.83 (+3.65)** | **40.27 (+2.69)** | **42.04 (+2.52)** | **93.58** | **17.0%** | **41.0%** | 15.0% | 22.19M | 1.06× |
| **`0-Param Invariant Gate` (`Invalid ∨ AnyAlarm`, ZERO weights)** | **31%** | **42.41 (+3.23)** | **38.41 (+0.83)** | — | — | — | — | — | — | **0.66×** |
| **`0-Param Invariant Gate` (`Invalid ∨ AnyAlarm ∨ Exhausted`, ZERO weights)** | **49%** | **42.47 (+3.28)** | **39.29 (+1.71)** | — | — | — | — | — | — | **0.76×** |
| **`Adaptive C-MAV v2.1` (`pre=0.55, post=0.25`)** | 60% | **42.99 (+3.80)** | **39.90 (+2.32)** | **41.61 (+2.09)** | **92.72** | **17.0%** | **41.0%** | 15.0% | **17.42M** | **0.83×** |
| **`Post-Risk Strict` ($R_{\text{post}} \ge 0.50$)** | **35%** | **42.96 (+3.77)** | **38.71 (+1.13)** | **41.17 (+1.65)** | **89.94** | 19.0% | **41.0%** | **16.0%** | **14.39M** | **0.69×** |
| `Oracle max(A,B)` (Heterogeneous Diversity Ceiling) | — | 48.61 (+9.43) | 44.71 | 44.58 | 103.89 | 15.0% | 49.0% | 20.0% | 22.19M | 1.06× |

- **Bootstrap Uncertainty (`ALL100`, 10,000 resamples vs `Single v2@14`)**:
  - `C-MAV v2.1 (100%)`: `Δ = +3.65`, 95% CI `[-2.12, +9.44]`, $P(\Delta > 0) = 89.8\%$, `42W / 17T / 41L`, Judge non-tie accuracy `53/83 (63.9%)`.
  - `Adaptive (0.55 / 0.25)`: `Δ = +3.80`, 95% CI `[-1.82, +9.43]`, $P(\Delta > 0) = 91.3\%$, `44W / 17T / 39L`, `0.83×` tokens.
  - `Post-Risk Strict (0.50)`: `Δ = +3.77`, 95% CI `[-1.81, +9.40]`, $P(\Delta > 0) = 90.8\%$, `42W / 18T / 40L`, **`0.69×` tokens**.
  - `Oracle max(A,B)`: `Δ = +9.43`, 95% CI `[+3.60, +15.31]`, $P(\Delta > 0) = 99.9\%$ (`p < 0.001`).

---

## 2. Generalization Audit Across Split Panels (Zero Overfitting)

| Panel | `n` | `Single v2@14` | `C-MAV v2.1 (100%)` | `Adaptive (0.55/0.25)` | `Post-Risk (0.50)` | Judge Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `FIX20` (Dev) | 20 | 35.95 | 37.87 (`+1.92`) | 39.02 (`+3.07`, `0.84×`) | 37.16 (`+1.21`, `0.66×`) | `9/15 (60.0%)` |
| `HOLDOUT20` (Unseen) | 20 | 41.01 | 45.29 (`+4.28`) | 46.02 (`+5.00`, `0.87×`) | **48.52 (`+7.51`, `0.73×`)** | `13/19 (68.4%)` |
| `REMAIN60` (Unseen) | 60 | 39.65 | **43.67 (`+4.01`)** | 43.30 (`+3.65`, `0.82×`) | 43.04 (`+3.38`, `0.68×`) | `31/49 (63.3%)` |
| **`UNSEEN80` (Zero-Tuning)** | **80** | **39.99** | **44.07 (`+4.08`)** | **43.98 (`+3.99`, `0.83×`)** | **44.41 (`+4.42`, `0.69×`)** | **`44/68 (64.7%)`** |
| **`ALL100` (Full Benchmark)** | **100** | **39.18** | **42.83 (`+3.65`)** | **42.99 (`+3.80`, `0.83×`)** | **42.96 (`+3.77`, `0.69×`)** | **`53/83 (63.9%)`** |

---

## 3. Breakdown by Labor Bucket, File Type, and Domain (`ALL100`)

### By Human Labor Bucket
| Bucket | `n` | `Single v2` | `C-MAV v2.1` | `Δ C-MAV` | `Post-Risk 0.50` | `Δ Post-Risk` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `<=1h` | 16 | 40.05 | 47.39 | `+7.34` | **53.76** | **`+13.72`** |
| `1-2h` | 33 | 44.71 | 45.76 | `+1.05` | **47.42** | **`+2.71`** |
| `>2h` | 51 | 35.34 | **39.51** | **`+4.17`** | 36.68 | `+1.34` |

### By Primary File Type
| File Type | `n` | `Single v2` | `C-MAV v2.1` | `Δ C-MAV` | `Post-Risk 0.50` | `Δ Post-Risk` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| PPT | 27 | 40.61 | **49.84** | **`+9.23`** | 46.74 | `+6.13` |
| Excel | 22 | 43.97 | 45.92 | `+1.96` | **48.39** | **`+4.43`** |
| Other / Multi-file / PDF | 18 | 28.96 | 32.90 | `+3.93` | **38.40** | **`+9.43`** |
| Word | 33 | 40.40 | 40.45 | `+0.05` | 38.73 | `-1.68` |

### By Domain
| Domain | `n` | `Single v2` | `C-MAV v2.1` | `Δ C-MAV` | `Post-Risk 0.50` | `Δ Post-Risk` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Engineering & Technology | 10 | 48.91 | **56.29** | **`+7.38`** | 53.11 | `+4.20` |
| Other | 18 | 36.65 | 44.79 | `+8.14` | **45.59** | **`+8.94`** |
| Administrative Affairs | 9 | 37.37 | **42.75** | **`+5.37`** | 39.10 | `+1.72` |
| Education & Examination | 25 | 37.25 | 40.95 | `+3.71` | **43.70** | **`+6.45`** |
| Business Operations | 20 | 42.28 | 44.91 | `+2.64` | **45.68** | **`+3.40`** |
| Financial Data | 4 | 36.31 | 35.62 | `-0.70` | 35.62 | `-0.70` |
| Academic Papers | 14 | 36.53 | 33.21 | `-3.32` | 31.70 | `-4.82` |
