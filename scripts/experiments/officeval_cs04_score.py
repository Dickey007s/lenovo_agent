"""Score CS04's exact final artifacts with the frozen OfficeVal verifier."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
from officeval_rg20 import fingerprint, read, write
from officeval_rg_grade import grade_new

ROOT = REPO / "outputs/officeval-cs04-20261125/runs/v3"
CS02R = REPO / "outputs/officeval-cs02r-20261124"
UPSTREAM = REPO / "outputs/officeval-full-20261123/upstream"
ACTIVE = {"officeval_089", "officeval_097", "officeval_099"}


def grade_one(treatment, lane, task):
    folder = ROOT / treatment / lane / task
    result = read(folder / "result.json")
    if fingerprint(folder / "delivery") != result["files"]:
        raise ValueError(f"delivery hash mismatch: {treatment}/{lane}/{task}")
    grade = grade_new(task, result, folder, UPSTREAM)
    grade["cs04_binding"] = {"task": task, "execution": result["status"], "artifact_sha256": result["files"],
                             "treatment": treatment, "source": "CS04 v3 final bytes"}
    path = folder.parent / "grader" / f"{task}.json"
    path.write_text(json.dumps(grade, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return grade


def score_value(g):
    n = g.get("normalized")
    return None if n is None else 100 * n


def main():
    manifest = read(ROOT / "manifest.json")
    tasks = manifest["tasks"]
    if len(tasks) != 20 or len(set(tasks)) != 20:
        raise ValueError("expected the frozen 20-task denominator")
    scores = {}
    for treatment in ("atomic", "partial"):
        scores[treatment] = {}
        for lane in ("C", "D"):
            scores[treatment][lane] = {}
            for task in tasks:
                path = ROOT / treatment / lane / "grader" / f"{task}.json"
                grade = read(path) if task not in ACTIVE else grade_one(treatment, lane, task)
                scores[treatment][lane][task] = score_value(grade)
    output = {"tasks": tasks, "denominator": 20, "active_tasks": sorted(ACTIVE), "scores_0_to_100": scores,
              "scoring": "same deterministic OfficeVal verifier; reuse only frozen non-active exact artifacts",
              "seed_scores_from_parent": {}}
    source = Path(manifest["parent"])
    source = source if source.is_absolute() else REPO / source
    for task in tasks:
        arm = manifest["seed_arms"][task]
        output["seed_scores_from_parent"][task] = score_value(read(source / arm / "grader" / f"{task}.json"))
    write(ROOT / "official-scores.json", output)
    print(json.dumps({"active": {t: {arm: scores["atomic"][arm][t] for arm in ("C", "D")} for t in sorted(ACTIVE)},
                      "partial": {t: {arm: scores["partial"][arm][t] for arm in ("C", "D")} for t in sorted(ACTIVE)}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
