"""Freeze paired C/D decisions before local OfficeVal grading for FIX20-03."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import sys
from pathlib import Path
from statistics import mean
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from officeval_hg_report import actual_artifacts
from officeval_rg_grade import grade_new, read, sha256

REPO = Path(__file__).resolve().parents[2]
MANIFEST = Path("outputs/officeval-cs02r-20261124/manifest.json")
OLD_DECISIONS = Path("outputs/officeval-fix20-02-20261125/policy-decisions.json")
SEED = Path("outputs/officeval-cs04-20261125/runs/v3/partial/C")
ROOT = Path("outputs/officeval-fix20-03-20261125")
SCORER_PY = REPO / "outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe"
UPSTREAM = Path("outputs/officeval-full-20261123/upstream")
REPORT = Path("docs/evidence/DEMO2-FIX20-03-RESULTS-20261125.md")
TASK_REPORTS = Path("docs/evidence/DEMO2-FIX20-03-TASKS")
PANEL = "facc9b61b65b1de6fcff11ab7f434ff519282a3b4d6d4e9d04f5eb76294f0bfd"


def digest_map(value: dict[str, str]) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def immutable(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def task_result(arm: str, task: str, seed_hashes: dict[str, str]) -> tuple[Path, dict, dict[str, str]]:
    folder = ROOT / arm / "tasks" / task
    result_path = folder / "result.json"
    attempt_path = folder / "attempt.json"
    if not result_path.is_file() or not attempt_path.is_file():
        raise FileNotFoundError(f"generation incomplete: {arm}/{task}")
    result = read(result_path)
    attempt = read(attempt_path)
    if not isinstance(result, dict) or not isinstance(result.get("status"), str):
        raise ValueError(f"invalid result receipt: {arm}/{task}")
    if not isinstance(attempt, dict):
        raise ValueError(f"invalid attempt receipt: {arm}/{task}")
    if not isinstance(result.get("files"), dict):
        raise ValueError(f"missing file hash map: {arm}/{task}")
    hashes = actual_artifacts(folder, result)
    if (hashes is None and result.get("status") != "submitted" and result.get("candidate_available") is False
            and result.get("files") == {} and result.get("changed_files") == []):
        # Some unchanged attempts materialize the complete unchanged seed. Accept only exact byte identity.
        materialized = actual_artifacts(folder, {"files": seed_hashes})
        if materialized == seed_hashes:
            hashes = {}
    if hashes is None or hashes != dict(sorted(result["files"].items())):
        raise ValueError(f"delivery bytes do not match result: {arm}/{task}")
    return folder, {"result": result, "attempt": attempt}, hashes


def manifest() -> dict:
    value = read(MANIFEST)
    generated = ROOT / "manifest.json"
    freeze_path = ROOT / "freeze.json"
    if not generated.is_file() or not freeze_path.is_file():
        raise FileNotFoundError("FIX20-03 manifest/freeze receipts are not complete")
    actual = read(generated)
    if actual.get("tasks") != value.get("tasks"):
        raise ValueError("FIX20-03 manifest task panel differs from frozen CS-02r manifest")
    if read(freeze_path).get("cs02r_manifest_sha256") != sha256(MANIFEST):
        raise ValueError("FIX20-03 freeze does not bind the exact CS-02r manifest")
    if value.get("tasks") is None or hashlib.sha256(("\n".join(value["tasks"]) + "\n").encode()).hexdigest() != PANEL:
        raise ValueError("FIX20 task panel mismatch")
    return value


def select() -> None:
    from scripts.experiments.officeval_fix20_select import choose
    from scripts.experiments.officeval_fix20_plus import choose_plus

    m, old = manifest(), read(OLD_DECISIONS)
    if old.get("panel") != PANEL or list(old.get("items", {})) != m["tasks"]:
        raise ValueError("FIX20-02 frozen panel mismatch")
    if any((ROOT / arm / "grader").exists() for arm in ("C", "D")):
        raise ValueError("grading output already exists; selection freeze must precede scoring")
    frozen_methods = old.get("methods", {})
    selector_paths = [Path(__file__).with_name("officeval_fix20_select.py"),
                      Path(__file__).with_name("officeval_fix20_plus.py"),
                      Path(__file__).with_name("officeval_cs_survey.py"),
                      Path(__file__).with_name("officeval_cs_audit.py")]
    for path in selector_paths:
        if frozen_methods.get(path.name) != sha256(path):
            raise ValueError(f"FIX20-02 frozen selector/method drift: {path.name}")
    decisions = {}
    for task in m["tasks"]:
        seed_dir = SEED / task / "delivery"
        seed_info = read(SEED / task / "result.json")
        seed_hashes = actual_artifacts(SEED / task, seed_info)
        if seed_hashes is None or seed_hashes != old["items"][task]["base"]:
            raise ValueError(f"seed differs from FIX20-02 frozen B: {task}")
        instruction = read(Path("outputs/ov-full-data/tasks") / f"{task}.json")["instruction"]
        contract = m["contracts"][task]
        branches = {}
        for arm in ("C", "D"):
            folder, receipts, hashes = task_result(arm, task, seed_hashes)
            result, attempt = receipts["result"], receipts["attempt"]
            if not set(hashes) <= {u["name"] for u in contract["units"]}:
                raise ValueError(f"unexpected deliverable name: {arm}/{task}")
            fresh = bool(hashes and hashes != seed_hashes and result["status"] == "submitted")
            if bool(result.get("candidate_available")) != bool(hashes):
                raise ValueError(f"candidate_available disagrees with byte snapshot: {arm}/{task}")
            v = choose(instruction, contract, seed_dir, folder / "delivery")
            if type(v.get("accepted")) is not bool:
                raise ValueError(f"invalid V selector response: {arm}/{task}")
            w = choose_plus({"id": task, "inputs": m.get("inputs", {}).get(task)}, instruction,
                            contract, seed_dir, folder / "delivery", v)
            if type(w.get("accepted")) is not bool:
                raise ValueError(f"invalid W selector response: {arm}/{task}")
            branches[arm] = {
                "seed": seed_hashes, "candidate": hashes, "fresh": fresh,
                "status": result["status"], "W": fresh and w["accepted"],
                "v_gate": v, "w_gate": w,
                "result_sha256": sha256(folder / "result.json"),
                "attempt_sha256": sha256(folder / "attempt.json"),
                "attempt_facts": {k: attempt.get(k) for k in ("request_attempts", "http_status", "tool_returned", "usage")},
            }
        decisions[task] = {"B": seed_hashes, **branches}

    methods = [Path(__file__), Path(__file__).with_name("officeval_fix20_select.py"),
               Path(__file__).with_name("officeval_fix20_plus.py"),
               Path(__file__).with_name("officeval_cs_survey.py"), Path(__file__).with_name("officeval_cs_audit.py"),
               MANIFEST, OLD_DECISIONS]
    immutable(ROOT / "selection-freeze.json", {
        "experiment": "FIX20-03", "panel": PANEL,
        "methods": {str(p): sha256(p) for p in methods},
        "selection_precedes_grading": True, "items": decisions,
    })


def normalized(receipt: dict) -> float | None:
    value = receipt.get("normalized")
    if value is None:
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("invalid normalized official score")
    return float(value) * 100


def confirmed_rule_diff(baseline: dict, candidate: dict) -> dict | None:
    old, new = baseline.get("official"), candidate.get("official")
    if not isinstance(old, dict) or not isinstance(new, dict) or old.get("status") != "ok" or new.get("status") != "ok":
        return None

    def positive_hits(outcome: dict) -> dict[str, bool]:
        items = outcome.get("dim2_items")
        if not isinstance(items, list):
            return {}
        return {str(item["rule"]): item["hit"] for item in items if isinstance(item, dict)
                and isinstance(item.get("rule"), str) and type(item.get("hit")) is bool
                and isinstance(item.get("max_delta"), (int, float)) and item["max_delta"] > 0}

    before, after = positive_hits(old), positive_hits(new)
    common = before.keys() & after.keys()
    return {
        "comparable_positive_rules": len(common),
        "lost_prior_hits": sorted(rule for rule in common if before[rule] and not after[rule]),
        "gained_hits": sorted(rule for rule in common if after[rule] and not before[rule]),
    }


def grade_receipt(task: str, arm: str, info: dict, hashes: dict[str, str], frozen_hash: str,
                  grader_root: Path) -> tuple[float | None, Path | None]:
    if not info["fresh"]:
        return None, None
    folder = ROOT / arm / "tasks" / task
    result = info["result"]
    if result["status"] != "submitted":
        return None, None
    artifact_id = digest_map(hashes)
    receipt = grader_root / task / f"{artifact_id}.json"
    if not receipt.exists():
        response = grade_new(task, {"status": "submitted", "files": hashes}, folder, UPSTREAM)
        immutable(receipt, {**response, "files": hashes, "artifact_snapshot_sha256": artifact_id,
                            "frozen_selection_sha256": frozen_hash, "graded_from": arm})
    saved = read(receipt)
    if (saved.get("task") != task or saved.get("execution") != "submitted" or saved.get("files") != hashes
            or saved.get("artifact_snapshot_sha256") != artifact_id
            or saved.get("frozen_selection_sha256") != frozen_hash):
        raise ValueError(f"unbound official grade receipt: {task}/{arm}")
    return normalized(saved), receipt


def fmt(value: float | None) -> str:
    return "NA" if value is None else f"{value:.2f}"


def link(label: str, path: Path) -> str:
    rel = Path(os.path.relpath(path, REPORT.parent)).as_posix()
    return f"[{label}]({quote(rel, safe='/._-')})"


def pairs(rows: dict, left: str, right: str, group: list[str]) -> tuple[float | None, str, int]:
    ids = [t for t in group if rows[t].get(left) is not None and rows[t].get(right) is not None]
    if not ids:
        return None, "0 / 0 / 0", 0
    delta = [rows[t][left] - rows[t][right] for t in ids]
    win = sum(x > 1e-8 for x in delta)
    loss = sum(x < -1e-8 for x in delta)
    return mean(delta), f"{win} / {len(delta)-win-loss} / {loss}", len(ids)


def write_task_report(task: str, row: dict, frozen: dict, grade_paths: dict) -> None:
    out = TASK_REPORTS / f"{task}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(out)
    lines = [f"# {task} FIX20-03 receipt", "", "Selection and delivery hashes were frozen before official grading.", "",
             f"B: `{digest_map(frozen['B'])}`", ""]
    for arm in ("C", "D"):
        item = frozen[arm]
        lines += [f"## {arm}", "", f"Status `{item['status']}`; fresh candidate `{item['fresh']}`; W accepted `{item['W']}`.",
                  f"Candidate snapshot: `{digest_map(item['candidate'])}`", "",
                  f"[attempt](../../../outputs/officeval-fix20-03-20261125/{arm}/tasks/{task}/attempt.json) · "
                  f"[result](../../../outputs/officeval-fix20-03-20261125/{arm}/tasks/{task}/result.json) · "
                  f"[V/W selection freeze](../../../outputs/officeval-fix20-03-20261125/selection-freeze.json)", ""]
        if grade_paths.get(arm):
            rel = Path(os.path.relpath(grade_paths[arm], out.parent)).as_posix()
            lines.append(f"Official candidate grade: [{fmt(row.get('Raw'+arm))}]({quote(rel, safe='/._-')})")
        else:
            lines.append("Official candidate grade: NA (no fresh submitted candidate).")
        lines.append(f"P-route realized score: {fmt(row.get('P'+arm))}; W-route realized score: {fmt(row.get('W'+arm))}; B: {fmt(row.get('B'))}.")
        diff = row.get(f"confirmed_rule_diff_{arm}")
        if diff is None:
            lines.append("Positive verifier-rule changes: NA (no comparable valid official rule detail).")
        else:
            lines.append(f"Positive verifier-rule hits lost/gained vs B: {len(diff['lost_prior_hits'])}/{len(diff['gained_hits'])} across {diff['comparable_positive_rules']} comparable rules.")
            if diff["lost_prior_hits"]:
                lines.append("Lost prior positive rule hits: " + "; ".join(diff["lost_prior_hits"]))
            if diff["gained_hits"]:
                lines.append("New positive rule hits: " + "; ".join(diff["gained_hits"]))
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")


def grade(v2: bool = False) -> None:
    m = manifest()
    freeze_path = ROOT / "selection-freeze.json"
    frozen = read(freeze_path)
    if frozen.get("selection_precedes_grading") is not True or frozen.get("panel") != PANEL:
        raise ValueError("selection freeze missing or invalid")
    frozen_hash = sha256(freeze_path)
    if v2:
        expected_python = SCORER_PY.resolve()
        if Path(sys.executable).resolve() != expected_python:
            raise RuntimeError(f"formal-v2 must run under {expected_python}; got {sys.executable}")
        control_path = ROOT / "formal-v2" / "positive-control" / "officeval_067.json"
        control = read(control_path)
        if not control.get("matches_historical_fix20_02"):
            raise RuntimeError("formal-v2 scorer positive control did not match FIX20-02")
        global REPORT, TASK_REPORTS
        REPORT = Path("docs/evidence/DEMO2-FIX20-03-RESULTS-20261125-FORMAL-V2.md")
        TASK_REPORTS = Path("docs/evidence/DEMO2-FIX20-03-TASKS-FORMAL-V2")
        grader_root = ROOT / "formal-v2" / "candidate-grader"
        result_root = ROOT / "formal-v2"
    else:
        grader_root = ROOT / "candidate-grader"
        result_root = ROOT
    rows, paths = {}, {}
    for task in m["tasks"]:
        entry = frozen["items"][task]
        b_receipt_path = SEED / "grader" / f"{task}.json"
        b_receipt = read(b_receipt_path)
        b_map = actual_artifacts(SEED / task, read(SEED / task / "result.json"))
        bound = b_receipt.get("cs04_binding", b_receipt.get("cs_binding", {})).get("artifact_sha256", b_receipt.get("artifact_sha256"))
        if b_map != entry["B"] or bound != entry["B"] or b_receipt.get("task") != task:
            raise ValueError(f"historical B receipt is not bound to frozen seed: {task}")
        b = normalized(b_receipt)
        row = {"task": task, "B": b, "RawC": None, "RawD": None, "PC": b, "PD": b, "WC": b, "WD": b,
               "confirmed_rule_diff_C": None, "confirmed_rule_diff_D": None}
        paths[task] = {"B": b_receipt_path}
        for arm in ("C", "D"):
            folder, receipts, hashes = task_result(arm, task, entry["B"])
            if hashes != entry[arm]["candidate"] or sha256(folder / "result.json") != entry[arm]["result_sha256"]:
                raise ValueError(f"candidate bytes or receipt changed after selection: {arm}/{task}")
            score, receipt_path = grade_receipt(task, arm, {"fresh": entry[arm]["fresh"], "result": receipts["result"]},
                                                hashes, frozen_hash, grader_root)
            if receipt_path:
                row[f"Raw{arm}"] = score
                row[f"P{arm}"] = score
                row[f"W{arm}"] = score if entry[arm]["W"] else b
                row[f"confirmed_rule_diff_{arm}"] = confirmed_rule_diff(b_receipt, read(receipt_path))
                paths[task][arm] = receipt_path
            else:
                paths[task][arm] = None
        rows[task] = row

    # The JSON table is the machine-readable source of truth; null is NA.
    score_table = result_root / "score-table.json"
    immutable(score_table, {"experiment": "FIX20-03", "panel": PANEL, "frozen_selection_sha256": frozen_hash,
                            "fields": ["task", "B", "RawC", "RawD", "PC", "PD", "WC", "WD"],
                            "score_scale": "0-100", "rows": list(rows.values())})

    metadata = {x["id"]: x for x in m["metadata"]}
    report = ["# FIX20-03: paired C/D generation with frozen W selection", "",
              link("selection and byte-hash freeze", freeze_path) + " · " + link("machine score table", score_table), "",
              "RawC/RawD are official scores only for fresh submitted candidate bytes; otherwise NA. PC/PD use a fresh candidate score when available and otherwise retain B. WC/WD are realized outcomes, falling back to B when W rejects or there is no fresh candidate. Invalid scorer errors remain NA. Only historical B no_submission receipts may contribute zero.", "",
              "## Primary paired panel", "",
              "Primary rows share one denominator: tasks with non-null B, PC, PD, WC, and WD. D−C is positive when D scores higher.", "",
              "|Route|common n / 20|mean /100|labor weighted|price weighted|", "|---|---:|---:|---:|---:|"]
    all_ids = list(rows)
    primary_fields = ["B", "PC", "PD", "WC", "WD"]
    primary_common = [t for t in all_ids if all(rows[t][key] is not None for key in primary_fields)]
    for key in primary_fields:
        values = []
        for weight in (None, "human_labor_time", "task_price_proxy"):
            weights = [metadata[t][weight] if weight else 1 for t in primary_common]
            values.append(fmt(sum(rows[t][key] * w for t, w in zip(primary_common, weights)) / sum(weights)) if weights else "NA")
        report.append(f"|{key}|{len(primary_common)}/20|" + "|".join(values) + "|")

    report += ["", "## Own and paired denominators", "", "Raw candidate scores include only fresh submitted bytes. The paired denominator intersects each route with B.",
               "", "|Route|scored / own denominator|paired with B|own mean /100|B-paired mean|", "|---|---:|---:|---:|---:|"]
    for key in ("B", "RawC", "RawD", "PC", "PD", "WC", "WD"):
        own = [t for t in all_ids if rows[t][key] is not None]
        paired = [t for t in all_ids if rows[t]["B"] is not None and rows[t][key] is not None]
        own_mean = fmt(mean(rows[t][key] for t in own)) if own else "NA"
        paired_mean = fmt(mean(rows[t][key] for t in paired)) if paired else "NA"
        report.append(f"|{key}|{len(own)}/20|{len(paired)}|{own_mean}|{paired_mean}|")

    report += ["", "## Paired comparisons", "", "Primary pair comparisons use the single shared denominator above; paired differences are right minus left.",
               "", "|Pair|common n|mean delta|wins / ties / losses|", "|---|---:|---:|---|"]
    for left, right in (("B", "PC"), ("B", "PD"), ("B", "WC"), ("B", "WD"), ("PC", "PD"), ("WC", "WD")):
        delta, wtl, n = pairs(rows, right, left, primary_common)
        report.append(f"|{right} − {left}|{n}|{fmt(delta)}|{wtl}|")
    delta, wtl, n = pairs(rows, "RawD", "RawC", all_ids)
    report.append(f"|RawD − RawC (candidate-only)|{n}|{fmt(delta)}|{wtl}|")

    fresh_both = [t for t in all_ids if all(frozen["items"][t][arm]["fresh"] and frozen["items"][t][arm]["attempt_facts"].get("http_status") == 200 and frozen["items"][t][arm]["attempt_facts"].get("tool_returned") for arm in ("C", "D"))]
    report += ["", f"Descriptive paired fresh-return subset: {len(fresh_both)}/20 tasks had both HTTP 200 + tool return + fresh candidate bytes. "
               "This subset is descriptive, not the primary denominator.", ""]
    for left, right in (("RawC", "RawD"), ("WC", "WD")):
        delta, wtl, n = pairs(rows, right, left, fresh_both)
        report.append(f"- {right} − {left}: n={n}, mean delta {fmt(delta)}, wins/ties/losses {wtl}.")

    report += ["", "## Per task", "", link("task-level receipts", TASK_REPORTS), "",
               "|Task|C fresh / W|D fresh / W|B|Raw C|Raw D|P C|P D|W C|W D|C attempt|D attempt|", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    for task in all_ids:
        e, r = frozen["items"][task], rows[task]
        c, d = e["C"], e["D"]
        task_md = TASK_REPORTS / f"{task}.md"
        report.append("|" + "|".join([link(task, task_md), f"{c['fresh']} / {c['W']}", f"{d['fresh']} / {d['W']}",
                       fmt(r["B"]), fmt(r["RawC"]), fmt(r["RawD"]), fmt(r["PC"]), fmt(r["PD"]), fmt(r["WC"]), fmt(r["WD"]),
                       str(c["attempt_facts"].get("http_status")), str(d["attempt_facts"].get("http_status"))]) + "|")
        write_task_report(task, r, e, {"C": paths[task]["C"], "D": paths[task]["D"]})

    report += ["", "## Verifier rule changes vs B", "",
               "Where both official receipts expose matching positive `dim2_items` rules, count prior B hits lost and candidate hits gained. These are score-rule receipts, not independent semantic truth.",
               "", "|Arm|tasks with comparable rule detail|prior positive hits lost|positive hits gained|", "|---|---:|---:|---:|"]
    for arm in ("C", "D"):
        diffs = [rows[t][f"confirmed_rule_diff_{arm}"] for t in all_ids if rows[t][f"confirmed_rule_diff_{arm}"] is not None]
        lost = sum(len(d["lost_prior_hits"]) for d in diffs)
        gained = sum(len(d["gained_hits"]) for d in diffs)
        report.append(f"|{arm}|{len(diffs)}|{lost}|{gained}|")

    report += ["", "## Official score availability", "", "A candidate score is available only when the local official verifier returned status=ok; scorer errors remain NA.",
               "", "|Lane|fresh candidates|valid candidate scores|candidate scorer errors|", "|---|---:|---:|---:|"]
    for arm in ("C", "D"):
        fresh = sum(frozen["items"][t][arm]["fresh"] for t in all_ids)
        candidate_paths = [paths[t][arm] for t in all_ids if paths[t][arm] is not None]
        valid = sum(normalized(read(path)) is not None for path in candidate_paths)
        report.append(f"|{arm}|{fresh}|{valid}|{len(candidate_paths)-valid}|")
    report.append(f"|B|NA|{sum(rows[t]['B'] is not None for t in all_ids)}|{sum(rows[t]['B'] is None for t in all_ids)} historical NA|")

    attempts = [frozen["items"][t][arm]["attempt_facts"] for t in all_ids for arm in ("C", "D")]
    token_keys = ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens", "completion_tokens")
    complete_usage = [a["usage"] for a in attempts if isinstance(a.get("usage"), dict)
                      and all(type(a["usage"].get(k)) is int for k in token_keys)]
    total_tokens = {k: sum(u[k] for u in complete_usage) for k in token_keys}
    estimated_yuan = sum(total_tokens[k] * rate for k, rate in zip(token_keys, (0.15, 4.5, 13.5))) / 1_000_000
    report += ["", "## Calls and scorer provenance", "",
               f"Calls logged: {sum(int(a.get('request_attempts') or 0) for a in attempts)}; HTTP 200: {sum(a.get('http_status') == 200 for a in attempts)}; tool returned: {sum(a.get('tool_returned') is True for a in attempts)}; fresh submitted candidates: {sum(frozen['items'][t][arm]['fresh'] for t in all_ids for arm in ('C','D'))}.",
               f"Complete usage receipts: {len(complete_usage)}/40; cache-hit/miss/completion tokens={total_tokens}; estimated generation usage cost {estimated_yuan:.4f} yuan for known receipts using the same 0.15/4.5/13.5 yuan per-million rates as FIX20-02. Missing receipt details are not zero. Candidate scoring uses local official `core.worker.run_verifier`; this evaluator makes no paid model or hosted-grader calls. Invalid scorer receipts remain NA, not zero.",
               "", "Win/loss counts are descriptive for this fixed panel, not evidence of generalization. Weighted means are sensitivity analyses, not realized savings. A passed file gate or W selection does not prove semantic correctness."]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(report) + "\n")


def scorer_environment() -> dict:
    packages = {name: importlib.metadata.version(name) for name in ("python-docx", "python-pptx", "openpyxl")}
    import docx, openpyxl, pptx
    return {"sys_executable": str(Path(sys.executable).resolve()), "sys_prefix": str(Path(sys.prefix).resolve()),
            "python_version": sys.version, "packages": packages,
            "module_files": {"docx": docx.__file__, "pptx": pptx.__file__, "openpyxl": openpyxl.__file__}}


def positive_control() -> None:
    expected_python = SCORER_PY.resolve()
    if Path(sys.executable).resolve() != expected_python:
        raise RuntimeError(f"positive control must run under {expected_python}; got {sys.executable}")
    env = scorer_environment()
    control_root = Path("outputs/officeval-fix20-03-20261125/formal-v2")
    env_path = control_root / "scorer-environment.json"
    immutable(env_path, env)

    task = "officeval_067"
    old_folder = Path("outputs/officeval-fix20-02-20261125/tasks") / task
    old_result = read(old_folder / "result.json")
    old_hashes = actual_artifacts(old_folder, old_result)
    if old_result.get("status") != "submitted" or old_hashes is None:
        raise ValueError("FIX20-02 positive-control candidate is not a valid frozen submission")
    historical = read(Path("outputs/officeval-fix20-02-20261125/candidate-grader") / f"{task}.json")
    if historical.get("task") != task or historical.get("files") != old_hashes:
        raise ValueError("FIX20-02 positive-control grade is not bound to its candidate bytes")
    fresh = grade_new(task, old_result, old_folder, UPSTREAM)
    projection = lambda x: {k: x.get(k) for k in ("status", "dim1_pass", "dim2_items", "total_score", "max_score")}
    matches = (fresh.get("normalized") == historical.get("normalized")
               and projection(fresh.get("official") or {}) == projection(historical.get("official") or {}))
    receipt = {"task": task, "candidate_files": old_hashes, "scorer_environment": env,
               "historical_fix20_02": historical, "rerun": fresh,
               "official_projection_matches": matches,
               "matches_historical_fix20_02": bool(matches)}
    immutable(control_root / "positive-control" / f"{task}.json", receipt)
    if not matches:
        raise RuntimeError("FIX20-02 positive-control candidate score/projection mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("select", "grade", "positive-control", "grade-v2"))
    args = parser.parse_args()
    if args.step == "select":
        select()
    elif args.step == "grade":
        grade()
    elif args.step == "positive-control":
        positive_control()
    else:
        grade(v2=True)
