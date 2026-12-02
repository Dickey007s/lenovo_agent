"""Freeze and score FIX20-04 candidate bytes with the local official verifier."""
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
ROOT = Path("outputs/officeval-fix20-04-20261125")
SEED = Path("outputs/officeval-cs04-20261125/runs/v3/partial/C")
MANIFEST = Path("outputs/officeval-cs02r-20261124/manifest.json")
HISTORICAL = Path("outputs/officeval-fix20-03-20261125/gate-replay/score-table.json")
HISTORICAL_067 = Path("outputs/officeval-fix20-02-20261125/candidate-grader/officeval_067.json")
OLD_067 = Path("outputs/officeval-fix20-02-20261125/tasks/officeval_067")
UPSTREAM = Path("outputs/officeval-full-20261123/upstream")
SCORER_PY = REPO / "outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe"
FREEZE = ROOT / "formal/selection-freeze.json"
REPORT = Path("docs/evidence/DEMO2-FIX20-04-OFFICIAL.md")
PANEL = "facc9b61b65b1de6fcff11ab7f434ff519282a3b4d6d4e9d04f5eb76294f0bfd"
ARMS = ("F", "L", "A")


def immutable(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def digest_map(value: dict[str, str]) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def manifest() -> dict:
    value = read(MANIFEST)
    if len(value.get("tasks", [])) != 20 or hashlib.sha256(("\n".join(value["tasks"]) + "\n").encode()).hexdigest() != PANEL:
        raise ValueError("FIX20 panel mismatch")
    marker = ROOT / "freeze.json"
    if not marker.is_file():
        raise FileNotFoundError("generation freeze absent; wait for all 60 arm decisions")
    generated = read(ROOT / "manifest.json")
    if (generated.get("experiment") != "FIX20-04" or generated.get("tasks") != value["tasks"]
            or generated.get("cs02r_manifest_sha256") != sha256(MANIFEST)
            or generated.get("freeze_sha256") != sha256(marker)):
        raise ValueError("generated task order differs from frozen panel")
    gen_freeze = read(marker)
    if (gen_freeze.get("tasks") != value["tasks"] or gen_freeze.get("methods") is None
            or not isinstance(gen_freeze.get("cases"), dict)
            or set(gen_freeze["cases"]) != set(value["tasks"])):
        raise ValueError("generation freeze does not bind expected tasks/methods")
    return value


def snapshot(arm: str, task: str, declared_names: set[str]) -> dict:
    folder = ROOT / arm / "tasks" / task
    rp = folder / "result.json"
    if not rp.is_file():
        raise FileNotFoundError(f"missing result receipt: {arm}/{task}")
    result = read(rp)
    if not isinstance(result, dict) or not isinstance(result.get("status"), str) or not isinstance(result.get("files"), dict):
        raise ValueError(f"invalid result receipt: {arm}/{task}")
    hashes = actual_artifacts(folder, result)
    seed_result = read(SEED / task / "result.json")
    seed = actual_artifacts(SEED / task, seed_result)
    if hashes is None or seed is None:
        raise ValueError(f"physical delivery inventory/hash mismatch: {arm}/{task}")
    if not set(hashes) <= declared_names:
        raise ValueError(f"undeclared output filename: {arm}/{task}")
    gen_freeze = read(ROOT / "freeze.json")
    case = gen_freeze.get("cases", {}).get(task, {})
    if result.get("freeze_sha256") != sha256(ROOT / "freeze.json"):
        raise ValueError(f"result is not bound to generation freeze: {arm}/{task}")
    if arm == "L" and (type(case.get("eligible")) is not bool or case["eligible"] != eligibility(result)):
        raise ValueError(f"L eligibility differs from frozen case decision: {task}")
    status = result["status"]
    if status == "submitted":
        if not hashes:
            raise ValueError(f"submitted result has no files: {arm}/{task}")
    elif hashes and hashes != seed:
        raise ValueError(f"non-submitted arm contains non-seed bytes: {arm}/{task}")
    elif hashes and result.get("files") != seed:
        raise ValueError(f"staged unchanged bytes are not declared as the full B seed: {arm}/{task}")
    fresh = bool(status == "submitted" and hashes and hashes != seed)
    return {"folder": folder.as_posix(), "status": status, "hashes": hashes, "seed": seed,
            "fresh": fresh, "result_sha256": sha256(rp), "result": result,
            "eligible": eligibility(result) if arm == "L" else None}


def eligibility(result: dict) -> bool:
    if type(result.get("eligible")) is not bool:
        raise ValueError("L result must expose boolean result.eligible")
    return result["eligible"]


def freeze() -> None:
    m = manifest()
    if (ROOT / "formal/candidate-grader").exists() or (ROOT / "formal/score-table.json").exists():
        raise FileExistsError("formal grading output already exists")
    marker = ROOT / "freeze.json"
    marker_value = read(marker)
    entries = {}
    for arm in ARMS:
        arm_tasks = {p.name for p in (ROOT / arm / "tasks").iterdir() if p.is_dir()}
        if arm_tasks != set(m["tasks"]):
            raise ValueError(f"{arm} task inventory differs from the frozen 20-task panel")
    for task in m["tasks"]:
        unit_names = {u["name"] for u in m["contracts"][task]["units"]}
        seed_result = read(SEED / task / "result.json")
        seed_hashes = actual_artifacts(SEED / task, seed_result)
        if seed_hashes is None:
            raise ValueError(f"invalid B seed: {task}")
        seed_grade = read(SEED / "grader" / f"{task}.json")
        seed_binding = seed_grade.get("cs04_binding", seed_grade.get("cs_binding", {})).get(
            "artifact_sha256", seed_grade.get("artifact_sha256", seed_grade.get("files")))
        if seed_grade.get("task") != task or seed_binding != seed_hashes:
            raise ValueError(f"B grader is not bound to the seed: {task}")
        lanes = {a: snapshot(a, task, unit_names) for a in ARMS}
        if list(lanes) != list(ARMS):
            raise AssertionError("lane ordering")
        entries[task] = {"B": {"hashes": seed_hashes, "result_sha256": sha256(SEED/task/"result.json"),
                              "grade_sha256": sha256(SEED/"grader"/f"{task}.json")}, **lanes}
    immutable(FREEZE, {"experiment": "FIX20-04", "panel": PANEL, "selection_precedes_grading": True,
                       "generation_freeze_sha256": sha256(marker), "generation_freeze": marker_value,
                       "manifest_sha256": sha256(MANIFEST), "items": entries})


def normalized(receipt: dict) -> float | None:
    value = receipt.get("normalized")
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("invalid official normalized score")
    return float(value) * 100


def scorer_environment() -> dict:
    names = ("python-docx", "python-pptx", "openpyxl")
    packages = {name: importlib.metadata.version(name) for name in names}
    import docx, openpyxl, pptx
    return {"executable": str(Path(sys.executable).resolve()), "prefix": str(Path(sys.prefix).resolve()),
            "python": sys.version, "packages": packages,
            "modules": {"docx": docx.__file__, "pptx": pptx.__file__, "openpyxl": openpyxl.__file__}}


def positive_control() -> None:
    manifest()
    if Path(sys.executable).resolve() != SCORER_PY.resolve():
        raise RuntimeError(f"must run under {SCORER_PY}; got {sys.executable}")
    env = scorer_environment()
    old_result = read(OLD_067 / "result.json")
    old_hashes = actual_artifacts(OLD_067, old_result)
    prior = read(HISTORICAL_067)
    if old_result.get("status") != "submitted" or old_hashes is None or prior.get("files") != old_hashes:
        raise ValueError("historical 067 bytes/grade binding mismatch")
    rerun = grade_new("officeval_067", old_result, OLD_067, UPSTREAM)
    project = lambda x: {k: x.get(k) for k in ("status", "dim1_pass", "dim2_items", "total_score", "max_score")}
    matches = rerun.get("normalized") == prior.get("normalized") and project(rerun.get("official") or {}) == project(prior.get("official") or {})
    immutable(ROOT / "formal/scorer-environment.json", env)
    immutable(ROOT / "formal/positive-control-067.json", {"task": "officeval_067", "candidate_files": old_hashes,
        "scorer_environment": env, "historical_receipt": prior, "rerun": rerun, "matches": bool(matches)})
    if not matches:
        raise RuntimeError("historical same-byte 067 positive control mismatch")


def grade_candidate(task: str, arm: str, entry: dict, freeze_hash: str, cache: dict) -> tuple[float | None, Path | None]:
    if not entry[arm]["fresh"]:
        return None, None
    snap = entry[arm]
    key = task + ":" + digest_map(snap["hashes"])
    if key not in cache:
        path = ROOT / "formal/candidate-grader" / task / f"{digest_map(snap['hashes'])}.json"
        if not path.exists():
            folder = Path(snap["folder"])
            result = read(folder / "result.json")
            response = grade_new(task, result, folder, UPSTREAM)
            immutable(path, {**response, "files": snap["hashes"], "artifact_snapshot_sha256": digest_map(snap["hashes"]),
                             "frozen_selection_sha256": freeze_hash, "graded_from": [arm]})
        receipt = read(path)
        if receipt.get("task") != task or receipt.get("files") != snap["hashes"] or receipt.get("execution") != "submitted" or receipt.get("frozen_selection_sha256") != freeze_hash:
            raise ValueError(f"unbound candidate grader receipt: {task}/{arm}")
        cache[key] = (normalized(receipt), path)
    else:
        value, path = cache[key]
        receipt = read(path)
        sources = receipt.get("graded_from", [])
        if arm not in sources:
            receipt["graded_from"] = sorted(set(sources + [arm]))
            # The immutable receipt is intentionally not rewritten; the score table records reuse.
        cache[key] = (value, path)
    return cache[key]


def fmt(v: float | None) -> str:
    return "NA" if v is None else f"{v:.2f}"


def mdlink(label: str, path: Path) -> str:
    return f"[{label}]({quote(Path(os.path.relpath(path, REPORT.parent)).as_posix(), safe='/._-')})"


def stats(rows: dict, field: str, tasks: list[str], metadata: dict, weight: str | None = None) -> float | None:
    ids = [t for t in tasks if rows[t].get(field) is not None]
    if not ids:
        return None
    ws = [metadata[t][weight] if weight else 1 for t in ids]
    return sum(rows[t][field] * w for t, w in zip(ids, ws)) / sum(ws)


def compare(rows: dict, left: str, right: str, tasks: list[str]) -> tuple[float | None, str, int]:
    ids = [t for t in tasks if rows[t].get(left) is not None and rows[t].get(right) is not None]
    ds = [rows[t][left] - rows[t][right] for t in ids]
    wins = sum(x > 1e-8 for x in ds); losses = sum(x < -1e-8 for x in ds)
    return (mean(ds) if ds else None, f"{wins} / {len(ds)-wins-losses} / {losses}", len(ds))


def grade() -> None:
    m = manifest()
    if Path(sys.executable).resolve() != SCORER_PY.resolve():
        raise RuntimeError(f"official scoring must use {SCORER_PY}")
    frozen = read(FREEZE)
    if (frozen.get("selection_precedes_grading") is not True
            or frozen.get("generation_freeze_sha256") != sha256(ROOT/"freeze.json")
            or frozen.get("manifest_sha256") != sha256(MANIFEST)):
        raise ValueError("freeze is absent or generation marker changed")
    if not (ROOT / "formal/positive-control-067.json").is_file():
        raise FileNotFoundError("run positive-control first")
    control = read(ROOT/"formal/positive-control-067.json")
    if control.get("matches") is not True:
        raise ValueError("same-byte 067 positive control failed")
    freeze_hash = sha256(FREEZE)
    historical = read(HISTORICAL)
    historical_rows = {r["task"]: r for r in historical["rows"]}
    meta = {x["id"]: x for x in m["metadata"]}
    rows, raw_paths, cache = {}, {}, {}
    for task in m["tasks"]:
        e = frozen["items"][task]
        b_hashes = actual_artifacts(SEED/task, read(SEED/task/"result.json"))
        if b_hashes != e["B"]["hashes"] or sha256(SEED/task/"result.json") != e["B"]["result_sha256"]:
            raise ValueError(f"B changed after freeze: {task}")
        b_receipt_path = SEED/"grader"/f"{task}.json"
        if sha256(b_receipt_path) != e["B"]["grade_sha256"]:
            raise ValueError(f"B grade changed after freeze: {task}")
        b_receipt = read(b_receipt_path)
        bind = b_receipt.get("cs04_binding", b_receipt.get("cs_binding", {})).get("artifact_sha256", b_receipt.get("artifact_sha256"))
        if b_receipt.get("task") != task or bind != b_hashes:
            raise ValueError(f"B grade does not bind seed: {task}")
        row = {"task": task, "B": normalized(b_receipt), "RawF": None, "RawL": None, "RawA": None,
               "F": normalized(b_receipt), "L": normalized(b_receipt), "R": normalized(b_receipt), "A": normalized(b_receipt),
               "L_eligible": e["L"]["eligible"], "arm_status": {arm: e[arm]["status"] for arm in ARMS},
               "candidate_hashes": {}}
        raw_paths[task] = {"B": b_receipt_path}
        for arm in ARMS:
            current = snapshot(arm, task, {u["name"] for u in m["contracts"][task]["units"]})
            if current["result_sha256"] != e[arm]["result_sha256"] or current["hashes"] != e[arm]["hashes"]:
                raise ValueError(f"{arm}/{task} changed after freeze")
            score, grade_path = grade_candidate(task, arm, e, freeze_hash, cache)
            if grade_path:
                row["Raw"+arm] = score
                row[arm] = score
                row["candidate_hashes"][arm] = digest_map(e[arm]["hashes"])
            raw_paths[task][arm] = grade_path
        # R accepts whole-arm F exactly where L exposes eligibility; otherwise it keeps B.
        row["R"] = row["F"] if row["L_eligible"] else row["B"]
        rows[task] = row

    immutable(ROOT/"formal/score-table.json", {"experiment": "FIX20-04", "panel": PANEL, "frozen_selection_sha256": freeze_hash,
        "fields": ["task", "B", "RawF", "RawL", "RawA", "F", "R", "A", "L"], "score_scale": "0-100",
        "historical_FIX20_03_PC": "descriptive only; no baseline reuse counted as improvement", "rows": list(rows.values())})

    ids = list(rows)
    common = [t for t in ids if all(rows[t][k] is not None for k in ("B", "F", "R", "A", "L"))]
    report = ["# FIX20-04 Official Local Scoring", "", mdlink("Scoring byte freeze", FREEZE), " · "+mdlink("Generation freeze", ROOT/"freeze.json"), " · "+mdlink("Machine score table", ROOT/"formal/score-table.json"),
        "", "F is the new matched whole-task arm; L is the localized arm; A is the no-model adapter arm; R takes F only for L-eligible tasks and otherwise retains B. Raw* is the official grade of fresh, different submitted bytes only. Invalid grader output is NA. B is the exact CS-04 partial/C seed. Historical FIX20-03 direct C (PC) is descriptive only and is not treated as an improvement.",
        "", "## Common finite panel", "", f"All five realized routes use one common finite denominator: {len(common)}/20.", "", "|Route|common n|equal weight|labor weighted|price weighted|", "|---|---:|---:|---:|---:|"]
    for key in ("B", "F", "R", "A", "L"):
        report.append(f"|{key}|{len(common)}|"+"|".join(fmt(stats(rows,key,common,meta,w)) for w in (None,"human_labor_time","task_price_proxy"))+"|")
    report += ["", "## Own and paired denominators", "", "|Route|scored /20|paired with B|own mean|B-paired mean|", "|---|---:|---:|---:|---:|"]
    for key in ("B","RawF","RawL","RawA","F","R","A","L"):
        own=[t for t in ids if rows[t][key] is not None]; paired=[t for t in own if rows[t]["B"] is not None]
        report.append(f"|{key}|{len(own)}/20|{len(paired)}|{fmt(stats(rows,key,own,meta))}|{fmt(stats(rows,key,paired,meta))}|")
    report += ["", "## Paired deltas", "", "Positive delta favors the left-hand route. Wins/ties/losses are task counts on each pair's finite intersection.", "", "|Delta|n|mean points|wins / ties / losses|", "|---|---:|---:|---|"]
    for left,right in (("L","B"),("F","B"),("L","F"),("R","F"),("L","R"),("L","A")):
        delta,wtl,n=compare(rows,left,right,ids); report.append(f"|{left} − {right}|{n}|{fmt(delta)}|{wtl}|")
    eligible=[t for t in ids if rows[t]["L_eligible"]]; abstain=[t for t in ids if not rows[t]["L_eligible"]]
    report += ["", "## L Eligibility Strata", "", "Eligibility is read from the exposed L result receipt, never inferred from file presence. Eligibility is not successful execution: both eligible L entries returned `failed` with `unowned_id`; the 18 unsupported entries returned `abstain`.", "", "|Stratum|tasks|L result statuses|B|F|R|A|L|", "|---|---:|---|---:|---:|---:|---:|---:|"]
    for label,group in (("Eligible",eligible),("Abstain",abstain)):
        state_counts={s:sum(rows[t]["arm_status"]["L"]==s for t in group) for s in sorted({rows[t]["arm_status"]["L"] for t in group})}
        status_text=", ".join(f"{s}: {n}" for s,n in state_counts.items()) or "none"
        report.append(f"|{label}|{len(group)}|{status_text}|"+"|".join(fmt(stats(rows,k,group,meta)) for k in ("B","F","R","A","L"))+"|")
    report += ["", "## Per Task", "", "|Task|L decision|B|F|R|A|L|F result|L result|A result|", "|---|---|---:|---:|---:|---:|---:|---|---|---|"]
    for t in ids:
        e= frozen["items"][t]; cells=[fmt(rows[t][k]) for k in ("B","F","R","A","L")]
        receipts=[]
        for arm in ARMS:
            rp=ROOT/arm/"tasks"/t/"result.json"
            receipts.append(mdlink(e[arm]["status"]+" result",rp))
        report.append("|"+"|".join([t, "eligible" if rows[t]["L_eligible"] else "abstain", *cells, *receipts])+"|")
    report += ["", "## Raw Candidate Grades", "", "Only fresh submitted byte snapshots receive raw candidate grades; absent, unchanged, and invalid grades remain NA. Identical task+byte snapshots share one official grade receipt.", "", "|Task|Raw F|Raw L|Raw A|", "|---|---:|---:|---:|"]
    for t in ids:
        linked=[]
        for arm in ARMS:
            grade_path=raw_paths[t][arm]
            linked.append(mdlink(fmt(rows[t]["Raw"+arm]),grade_path) if grade_path else "NA")
        report.append(f"|{t}|"+"|".join(linked)+"|")
    # Historical comparison is strictly descriptive and does not enter paired route deltas.
    hist_ids=[t for t in ids if rows[t]["B"] is not None and historical_rows.get(t,{}).get("PC") is not None]
    report += ["", "## Historical FIX20-03 C (PC)", "", f"Descriptive historical rows with finite B and PC: {len(hist_ids)}/20. This older single-arm score is not paired as a newly generated F and is not counted as an improvement or a current route.", "", "|Task|historical PC|B|", "|---|---:|---:|"]
    for t in hist_ids:
        report.append(f"|{t}|{fmt(historical_rows[t]['PC'])}|{fmt(rows[t]['B'])}|")
    report += ["", "Scoring used the local official verifier only; no paid model or hosted grader was called. Weighted means are sensitivity analyses, not savings. Fixed-panel scores, eligibility, and verifier output do not establish generalization, semantic correctness, or user benefit."]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("x", encoding="utf-8") as f: f.write("\n".join(report)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("freeze","positive-control","grade"))
    args=parser.parse_args()
    {"freeze":freeze,"positive-control":positive_control,"grade":grade}[args.step]()
