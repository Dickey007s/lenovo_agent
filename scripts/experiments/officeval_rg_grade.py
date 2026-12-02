"""Official OfficeVal grading scheduler for the requirements-guidance panel.

The runner writes each arm's ``grader/<task>.json`` only after a complete,
parseable result is present.  PA-equivalent artifacts reuse the frozen
official grade; D may reuse S when its result is byte-equivalent.  All other
submitted artifacts go through the same deterministic ``core.worker``
verifier used by ``officeval_score_lab.py``.  This module never treats an
exception or an incomplete result as a zero score.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time


ARMS = ("B", "S", "D")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def result_ready(path):
    try:
        value = read(path)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("status"), str):
        return None
    if not isinstance(value.get("files"), dict):
        return None
    if not isinstance(value.get("steps"), list) or not isinstance(value.get("events"), list):
        return None
    return value


def artifact_map(folder, result):
    mapping = result.get("files") or {}
    actual = {}
    delivery = folder / "delivery"
    for name, declared in mapping.items():
        path = delivery / str(name)
        if not path.is_file():
            raise ValueError(f"missing delivery: {name}")
        actual[str(name)] = sha256(path)
        if declared and actual[str(name)] != declared:
            raise ValueError(f"delivery hash mismatch: {name}")
    return actual


def same_result(left_folder, left, right_folder, right):
    try:
        return (left.get("status") == right.get("status") and
                artifact_map(left_folder, left) == artifact_map(right_folder, right))
    except (OSError, ValueError):
        return False


def parent_dir(root, parent):
    value = Path(parent)
    candidates = [value, root.parent / value, root.parent.parent / value, Path.cwd() / value]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    raise FileNotFoundError(f"parent not found: {parent}")


def load_grade(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    value = read(path)
    if not isinstance(value, dict) or "normalized" not in value:
        raise ValueError(f"invalid grader receipt: {path}")
    return value


def reused_grade(source, task, status, arm, reason, mapping):
    grade = dict(source)
    if grade.get("task") not in (None, task):
        raise ValueError(f"source grader task mismatch: {task}")
    if grade.get("execution") not in (None, status):
        raise ValueError(f"source grader/result mismatch: {task}")
    grade["task"] = task
    grade["execution"] = status
    grade["reuse_receipt"] = {
        "reused": True,
        "arm": arm,
        "reason": reason,
        "source_task": task,
        "artifact_sha256": mapping,
    }
    return grade


def grade_new(task, result, folder, upstream):
    """Run the repository's deterministic verifier, preserving unknown errors."""
    item = {"task": task, "execution": result["status"], "normalized": None}
    if result["status"] == "no_submission":
        item["normalized"] = 0.0
        return item
    if result["status"] != "submitted":
        item["grade_error"] = "unsupported execution status; not scored"
        return item
    sys.path.insert(0, str(upstream.resolve()))
    try:
        from core.worker import run_verifier
        from officeval_score_lab import check_document
        mapping = artifact_map(folder, result)
        # The scorer's config owns the COM-required task list; do not guess it.
        from core import config
        for name in mapping:
            check_document(folder / "delivery" / name, task[-3:] in config.COM_REQUIRED_VERIFIER_IDS)
        outcome = run_verifier(
            task[-3:], upstream.resolve() / "verifiers" / f"{task}_verifier.py",
            (folder / "delivery").resolve(), datetime.now(timezone.utc).isoformat(),
        )
        item["official"] = outcome
        if outcome.get("status") == "ok":
            maximum = float(outcome.get("max_score", 0) or 0)
            if maximum > 0 and outcome.get("dim1_pass"):
                item["normalized"] = max(0.0, float(outcome.get("total_score", 0)) / maximum)
            else:
                item["normalized"] = 0.0
        else:
            item["grade_error"] = "verifier did not return status=ok"
    except Exception as exc:
        item["grade_error"] = f"{type(exc).__name__}: {exc}"[:500]
    return item


def main(root, parent, upstream, poll_seconds):
    root = root.resolve()
    manifest = read(root / "manifest.json")
    tasks = list(manifest["tasks"])
    if len(tasks) != 20 or len(set(tasks)) != 20:
        raise ValueError(f"expected exactly 20 unique tasks, got {len(tasks)}")
    parent = parent_dir(root, parent)
    parent_manifest = read(parent / "manifest.json")
    if tasks != parent_manifest.get("tasks"):
        raise ValueError("root and parent task lists differ")

    # Wait for a stable, complete 20 x 3 result panel.  A result that is still
    # being atomically replaced simply remains pending and is never scored.
    while True:
        results = {}
        pending = []
        for arm in ARMS:
            for task in tasks:
                path = root / arm / task / "result.json"
                item = result_ready(path)
                if item is None:
                    pending.append(f"{arm}/{task}")
                else:
                    results[(arm, task)] = item
        if not pending:
            break
        time.sleep(poll_seconds)

    parent_results, parent_grades = {}, {}
    for task in tasks:
        p = parent / "PA" / task
        parent_results[task] = result_ready(p / "result.json")
        if parent_results[task] is None:
            raise ValueError(f"invalid parent result: {task}")
        parent_grades[task] = load_grade(parent / "PA" / "grader" / f"{task}.json")

    grades = {}
    for arm in ARMS:
        for task in tasks:
            folder = root / arm / task
            result = results[(arm, task)]
            source = None
            reason = None
            mapping = artifact_map(folder, result)
            if same_result(folder, result, parent / "PA" / task, parent_results[task]):
                source, reason = parent_grades[task], "byte-identical-to-parent-PA"
            elif arm == "D" and same_result(folder, result, root / "S" / task, results[("S", task)]):
                source, reason = grades[("S", task)], "byte-identical-to-S"
            if source is not None:
                grade = reused_grade(source, task, result["status"], arm, reason, mapping)
            else:
                grade = grade_new(task, result, folder, upstream)
            if grade.get("execution") != result["status"]:
                raise ValueError(f"grader/result status mismatch: {arm}/{task}")
            grades[(arm, task)] = grade
            save_atomic(root / arm / "grader" / f"{task}.json", grade)
        save_atomic(root / arm / "grader" / "progress.json", {
            "expected": len(tasks), "executed": len(tasks),
            "scored": sum(grades[(arm, t)].get("normalized") is not None for t in tasks),
            "arm": arm,
        })


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("parent", type=Path)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--poll-seconds", type=float, default=8.0)
    args = parser.parse_args()
    main(args.root, args.parent, args.upstream, args.poll_seconds)
