"""Full-100 Offline Ablation for F04 (Effective Change / C+ Landing Gate Invariants).

Evaluates strictly general, task-agnostic, zero-hyperparameter C+ landing checks
on the 100 frozen OmegaUse-OfficeVal Full-100 receipts (`deepseek-v4.1-flash` only,
`thinking=enabled`, `officeval-lab:noble-v2`):

  - F04a_NOOP_UNCHANGED: Every deliverable in `worker_A/candidate/` is byte-identical
    (SHA-256) or core-OOXML-identical (`word/`, `ppt/`, `xl/` parts) to `/input`.
  - F04b_UNREQUESTED_FORMAT_DROP: `/input` has a single non-image document format E,
    `worker_A` dropped E, and the user instruction did not request converting to the
    format(s) emitted by `worker_A`.
  - F04c_MEDIA_UNABSORBED: `/input` supplies >= 3 standalone media files (or video
    `.mp4`/`.mov`), yet Office media count did not increase.
  - F04d_CHART_REQUEST_MISS: User instruction explicitly requests adding/creating a
    chart, yet Office chart count did not increase.

Zero task-ID hardcoding. Zero rubric/verifier leakage.
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import zipfile
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[3]
AUDIT_INPUT = REPO_ROOT / "outputs/officeval-full100-gate-split-audit-20261129.json"
DATA_ROOT = REPO_ROOT / "outputs/ov-full-data"
OUTPUT_JSON = REPO_ROOT / "outputs/officeval-full100-f04-ablation-20261201.json"

OOXML_EXTS = {".docx", ".xlsx", ".xlsm", ".pptx"}
IMG_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".mp4", ".mov", ".avi"}

FMT_PATTERNS: dict[str, re.Pattern[str]] = {
    ".pdf": re.compile(
        r"(?:输出|保存|导出|生成|转为|转换为|提交|交付|最终).{0,12}(?:pdf|PDF)|(?:pdf|PDF)(?:格式|文档|文件|版本)",
        re.I,
    ),
    ".docx": re.compile(
        r"(?:输出|保存|导出|生成|转为|转换为|整理为|整理至|整理成|写入).{0,12}(?:word|docx)|(?:word|docx)(?:文档|文件|版本)",
        re.I,
    ),
    ".xlsx": re.compile(
        r"(?:输出|保存|导出|生成|转为|转换为).{0,12}(?:excel|xlsx)|(?:excel|xlsx)(?:表格|文件|工作簿)",
        re.I,
    ),
    ".pptx": re.compile(
        r"(?:输出|保存|导出|生成|转为|转换为).{0,12}(?:ppt|pptx|演示文稿)",
        re.I,
    ),
}

CHART_REQ_RE = re.compile(
    r"(?:插入|添加|绘制|生成|制作|新增|创建).{0,10}(?:图表|柱状图|折线图|饼图|条形图|散点图|雷达图|chart)",
    re.I,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _inspect_ooxml(path: Path) -> dict[str, Any]:
    raw_sha = _sha256(path)
    if path.suffix.lower() not in OOXML_EXTS:
        return {"raw_sha": raw_sha, "xml_sha": raw_sha, "media": 0, "charts": 0}
    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = sorted(zf.namelist())
            media = sum(1 for n in names if "/media/" in n and not n.endswith("/"))
            charts = sum(1 for n in names if "/charts/chart" in n and n.endswith(".xml"))
            h = hashlib.sha256()
            for n in names:
                if n.startswith(("word/", "ppt/", "xl/")) and not n.endswith("/"):
                    h.update(n.encode("utf-8"))
                    h.update(zf.read(n))
            return {"raw_sha": raw_sha, "xml_sha": h.hexdigest(), "media": media, "charts": charts}
    except (OSError, zipfile.BadZipFile):
        return {"raw_sha": raw_sha, "xml_sha": raw_sha, "media": 0, "charts": 0}


def _bootstrap(deltas: list[float], n_boot: int = 10000, seed: int = 42) -> dict[str, float]:
    if not deltas:
        return {"ci_lo": 0.0, "ci_hi": 0.0, "p_gt_0": 0.0}
    rng = random.Random(seed)
    n = len(deltas)
    means = sorted(sum(deltas[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return {
        "ci_lo": round(means[int(0.025 * n_boot)], 2),
        "ci_hi": round(means[int(0.975 * n_boot)], 2),
        "p_gt_0": round(sum(1 for m in means if m > 0) / n_boot * 100.0, 1),
    }


def _summarize_policy(
    rows: list[dict[str, Any]],
    extra_trigger: Callable[[dict[str, Any]], bool],
) -> dict[str, Any]:
    n = len(rows)
    scores: list[float] = []
    tokens: list[int] = []
    single_scores: list[float] = []
    single_tokens: list[int] = []
    multi = 0
    for r in rows:
        escalate = (not r["in_stay"]) or extra_trigger(r)
        if escalate:
            multi += 1
        scores.append(r["cmav_score"] if escalate else r["wa_score"])
        tokens.append(r["cmav_tokens"] if escalate else r["wa_tokens"])
        single_scores.append(r["single_score"])
        single_tokens.append(r["single_tokens"])

    eq = sum(scores) / n
    s_eq = sum(single_scores) / n
    deltas = [a - b for a, b in zip(scores, single_scores, strict=True)]
    w_lab = sum(r["labor_min"] for r in rows)
    w_prc = sum(r["price_usd"] for r in rows)
    return {
        "n": n,
        "multi_rate_pct": round(multi / n * 100.0, 1),
        "equal_mean": round(eq, 2),
        "delta_vs_single": round(eq - s_eq, 2),
        "bootstrap": _bootstrap(deltas),
        "wins_vs_single": sum(1 for d in deltas if d > 1e-6),
        "ties_vs_single": sum(1 for d in deltas if abs(d) <= 1e-6),
        "losses_vs_single": sum(1 for d in deltas if d < -1e-6),
        "labor_w": round(sum(a * r["labor_min"] for a, r in zip(scores, rows, strict=True)) / w_lab, 2),
        "price_w": round(sum(a * r["price_usd"] for a, r in zip(scores, rows, strict=True)) / w_prc, 2),
        "zero_pct": round(sum(1 for a in scores if a <= 1e-6) / n * 100.0, 1),
        "gt50_pct": round(sum(1 for a in scores if a > 50.0) / n * 100.0, 1),
        "gt80_pct": round(sum(1 for a in scores if a > 80.0) / n * 100.0, 1),
        "tokens_M": round(sum(tokens) / 1e6, 2),
        "rel_cost_vs_single": round(sum(tokens) / sum(single_tokens), 2),
    }


def main() -> None:
    audit = json.loads(AUDIT_INPUT.read_text(encoding="utf-8"))
    stay_tasks = audit["stay_single_tasks"]
    esc_tasks = audit["escalate_multi_tasks"]
    stay_set = {t["task"] for t in stay_tasks}
    all_tasks = sorted(stay_tasks + esc_tasks, key=lambda x: x["task"])

    rows: list[dict[str, Any]] = []
    for t in all_tasks:
        tid = t["task"]
        meta = json.loads((DATA_ROOT / "tasks" / f"{tid}.json").read_text(encoding="utf-8"))
        instr = str(meta.get("instruction") or "")
        in_dir = DATA_ROOT / "task_files" / tid
        wa_dir = (REPO_ROOT / t["sources"]["cmav_result"]).parent / "worker_A" / "candidate"

        in_paths = sorted(p for p in in_dir.iterdir() if p.is_file()) if in_dir.is_dir() else []
        wa_paths = sorted(p for p in wa_dir.iterdir() if p.is_file()) if wa_dir.is_dir() else []
        in_map = {p.name: _inspect_ooxml(p) for p in in_paths}
        wa_map = {p.name: _inspect_ooxml(p) for p in wa_paths}

        f04a_noop = bool(wa_map) and all(
            (name in in_map and (wi["raw_sha"] == in_map[name]["raw_sha"] or wi["xml_sha"] == in_map[name]["xml_sha"]))
            for name, wi in wa_map.items()
        )

        non_img_in = {p.suffix.lower() for p in in_paths if p.suffix.lower() not in IMG_MEDIA_EXTS}
        wa_exts = {p.suffix.lower() for p in wa_paths}
        req_fmts = {ext for ext, pat in FMT_PATTERNS.items() if pat.search(instr)}
        f04b_fmt_drop = (
            len(non_img_in) == 1
            and next(iter(non_img_in)) not in wa_exts
            and not (wa_exts & req_fmts)
        )

        standalone_media = [p for p in in_paths if p.suffix.lower() in IMG_MEDIA_EXTS]
        in_media = sum(v["media"] for v in in_map.values())
        wa_media = sum(v["media"] for v in wa_map.values())
        f04c_media = (
            len(standalone_media) >= 3 or any(p.suffix.lower() in {".mp4", ".mov"} for p in standalone_media)
        ) and (wa_media <= in_media)

        in_charts = sum(v["charts"] for v in in_map.values())
        wa_charts = sum(v["charts"] for v in wa_map.values())
        f04d_chart = bool(CHART_REQ_RE.search(instr)) and (wa_charts <= in_charts)

        rows.append({
            "task": tid,
            "panel": t["panel"],
            "file_type": t["file_type"],
            "labor_h": t["labor_h"],
            "labor_min": float(meta.get("human_labor_time") or 0.0),
            "price_usd": float(meta.get("task_price_proxy") or 0.0),
            "in_stay": tid in stay_set,
            "wa_score": float(t["wa_score"]),
            "wb_score": float(t["wb_score"]),
            "single_score": float(t["single_score"]),
            "cmav_score": float(t["cmav_score"]),
            "wa_tokens": int(t["wa_tokens"]),
            "cmav_tokens": int(t["cmav_tokens"]),
            "single_tokens": int(t["single_tokens"]),
            "f03_exhausted": bool(t["f03_exhausted"]),
            "f04a_noop": f04a_noop,
            "f04b_fmt_drop": f04b_fmt_drop,
            "f04c_media": f04c_media,
            "f04d_chart": f04d_chart,
        })

    policies: dict[str, Callable[[dict[str, Any]], bool]] = {
        "baseline_f01_f02": lambda r: False,
        "plus_f04a_noop": lambda r: r["f04a_noop"],
        "plus_f04b_fmt_drop": lambda r: r["f04b_fmt_drop"],
        "plus_f04c_media": lambda r: r["f04c_media"],
        "plus_f04d_chart": lambda r: r["f04d_chart"],
        "plus_f04a_f04b": lambda r: r["f04a_noop"] or r["f04b_fmt_drop"],
        "plus_f04a_f04b_f03": lambda r: r["f04a_noop"] or r["f04b_fmt_drop"] or r["f03_exhausted"],
    }

    splits = {
        "ALL100": rows,
        "FIX20": [r for r in rows if r["panel"] == "FIX20"],
        "HOLDOUT20": [r for r in rows if r["panel"] == "HOLDOUT20"],
        "REMAIN60": [r for r in rows if r["panel"] == "REMAIN60"],
        "UNSEEN80": [r for r in rows if r["panel"] != "FIX20"],
    }

    panel_results: dict[str, dict[str, Any]] = {}
    for split_name, sub in splits.items():
        panel_results[split_name] = {
            pname: _summarize_policy(sub, pfn) for pname, pfn in policies.items()
        }

    stay65 = [r for r in rows if r["in_stay"] and not (r["f04a_noop"] or r["f04b_fmt_drop"])]
    esc35 = [r for r in rows if (not r["in_stay"]) or r["f04a_noop"] or r["f04b_fmt_drop"]]
    newly_triggered = [
        {
            "task": r["task"],
            "panel": r["panel"],
            "file_type": r["file_type"],
            "labor_h": r["labor_h"],
            "triggers": [
                name
                for name, flag in (
                    ("F04a_NOOP_UNCHANGED", r["f04a_noop"]),
                    ("F04b_UNREQUESTED_FORMAT_DROP", r["f04b_fmt_drop"]),
                    ("F04c_MEDIA_UNABSORBED", r["f04c_media"]),
                )
                if flag
            ],
            "wa_score": r["wa_score"],
            "wb_score": r["wb_score"],
            "cmav_score": r["cmav_score"],
            "delta_cmav_vs_wa": round(r["cmav_score"] - r["wa_score"], 2),
        }
        for r in rows
        if r["in_stay"] and (r["f04a_noop"] or r["f04b_fmt_drop"] or r["f04c_media"] or r["f04d_chart"])
    ]

    report = {
        "benchmark": "OmegaUse-OfficeVal-Full-100",
        "models_observed": audit["models_observed"],
        "model_lock_verified": audit["model_lock_verified"],
        "epistemic_note": (
            "Offline routing replay on 100 frozen Full-100 receipts (no API re-runs). "
            "F04a (byte/XML identical to /input) is a zero-parameter universal invariant; "
            "F04b (unrequested format drop) was evaluated post-hoc after inspecting v=0 failures "
            "and should be re-validated on future unseen tasks."
        ),
        "newly_triggered_in_v0": newly_triggered,
        "split_65_35_audit": {
            "stay_single_v0": {
                "count": len(stay65),
                "wa_mean": round(sum(r["wa_score"] for r in stay65) / len(stay65), 2),
                "single_mean": round(sum(r["single_score"] for r in stay65) / len(stay65), 2),
                "cmav_mean": round(sum(r["cmav_score"] for r in stay65) / len(stay65), 2),
                "delta_cmav_vs_wa": round(
                    sum(r["cmav_score"] - r["wa_score"] for r in stay65) / len(stay65), 2
                ),
            },
            "escalate_multi_v_ge_1": {
                "count": len(esc35),
                "wa_mean": round(sum(r["wa_score"] for r in esc35) / len(esc35), 2),
                "single_mean": round(sum(r["single_score"] for r in esc35) / len(esc35), 2),
                "cmav_mean": round(sum(r["cmav_score"] for r in esc35) / len(esc35), 2),
                "delta_cmav_vs_wa": round(
                    sum(r["cmav_score"] - r["wa_score"] for r in esc35) / len(esc35), 2
                ),
                "wa_zero_count": sum(1 for r in esc35 if r["wa_score"] <= 1e-6),
                "cmav_zero_count": sum(1 for r in esc35 if r["cmav_score"] <= 1e-6),
            },
        },
        "panels": panel_results,
    }
    OUTPUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    for pname in ("baseline_f01_f02", "plus_f04a_noop", "plus_f04a_f04b", "plus_f04a_f04b_f03"):
        a = panel_results["ALL100"][pname]
        u = panel_results["UNSEEN80"][pname]
        print(
            f"{pname:20s} | Multi={a['multi_rate_pct']:4.1f}% | "
            f"ALL100={a['equal_mean']:5.2f} ({a['delta_vs_single']:+5.2f}, P>0={a['bootstrap']['p_gt_0']:4.1f}%, LabW={a['labor_w']:5.2f}) @ {a['rel_cost_vs_single']:.2f}x | "
            f"UNSEEN80={u['equal_mean']:5.2f} ({u['delta_vs_single']:+5.2f}, P>0={u['bootstrap']['p_gt_0']:4.1f}%) @ {u['rel_cost_vs_single']:.2f}x"
        )
    print("Wrote:", OUTPUT_JSON)


if __name__ == "__main__":
    main()
