"""Create an immutable score, reuse, dispatch, and cost report for HG lanes."""

import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = next(p for p in HERE.parents if (p / "outputs/ov-full-data/task_files").is_dir())
DEFAULT_UPSTREAM = REPO / "outputs/officeval-full-20261123/upstream"
ARMS = ("F", "B", "G", "S", "D")
PAIRS = (("F", "B", "F→B"), ("B", "G", "G−B"),
         ("F", "S", "S−F"), ("S", "D", "D−S"))

sys.path.insert(0, str(HERE.parent))
from officeval_rg_grade import read, sha256  # noqa: E402
from officeval_wo02_record import RATES, usage  # noqa: E402


def finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def result_read(path):
    try:
        value = read(path)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(value, dict) or not isinstance(value.get("status"), str):
        return None
    if not isinstance(value.get("files"), dict):
        return None
    return value


def actual_artifacts(folder, result):
    """Return a complete filename-to-byte-hash map, or None if not auditable."""
    delivery = folder / "delivery"
    declared = result.get("files")
    if not isinstance(declared, dict):
        return None
    try:
        physical = list(delivery.iterdir()) if delivery.exists() else []
        if any(p.is_symlink() or not p.is_file() for p in physical):
            return None
        actual_names = {p.name for p in physical}
        if actual_names != set(map(str, declared)):
            return None
        actual = {}
        for name, claimed in declared.items():
            if Path(str(name)).name != str(name) or str(name) in (".", ".."):
                return None
            path = delivery / str(name)
            digest = sha256(path)
            if claimed and str(claimed).lower() != digest:
                return None
            actual[str(name)] = digest
        return dict(sorted(actual.items()))
    except OSError:
        return None


def exact_same(task_rows, left, right):
    a, b = task_rows.get(left), task_rows.get(right)
    if not a or not b or not a["result"] or not b["result"]:
        return False
    return (a["result"]["status"] == b["result"]["status"] and
            a["artifact_hashes"] is not None and
            a["artifact_hashes"] == b["artifact_hashes"])


def safe_receipt_path(root, raw):
    path = (root / str(raw)).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    return path


def trace_refs(result):
    refs = result.get("steps") or []
    paths = []
    for item in refs:
        raw = item.get("path") if isinstance(item, dict) else item
        if isinstance(raw, str):
            paths.append(raw)
    return paths


def trace_owner(root, path):
    try:
        parts = path.relative_to(root / "traces").parts
    except ValueError:
        return "unattributed"
    return parts[1] if len(parts) >= 4 and parts[1] in ARMS else "unattributed"


def trace_identity(root, path):
    try:
        parts = path.relative_to(root / "traces").parts
    except ValueError:
        return str(path.resolve())
    if len(parts) >= 4:
        task, _arm, trace_id = parts[:3]
        return f"{task}/{trace_id}/{path.name}"
    return str(path.resolve())


def validated_replay(root, path, record):
    if trace_owner(root, path) != "G" or not isinstance(record.get("replay"), str):
        return False
    source_path = safe_receipt_path(root, record["replay"])
    if source_path is None or not source_path.is_file():
        return False
    try:
        parts = source_path.relative_to(root / "traces").parts
        source = read(source_path)
        task = path.relative_to(root / "traces").parts[0]
    except (ValueError, OSError, UnicodeError, json.JSONDecodeError):
        return False
    return (len(parts) >= 4 and parts[0] == task and parts[1] == "B" and
            source_path.name.startswith("step-") and isinstance(source, dict) and
            record.get("code") == source.get("code") and
            record.get("candidate_files") == source.get("candidate_files"))


def collect_traces(root, all_rows):
    audit = []
    replay_skipped = 0
    referenced = set()
    for task, arms in all_rows.items():
        for arm, row in arms.items():
            result = row["result"]
            if not result:
                continue
            for raw in trace_refs(result):
                path = safe_receipt_path(root, raw)
                if path is None or not path.is_file():
                    audit.append(f"{arm}/{task}: missing or out-of-root step receipt {raw}")
                elif path.name.startswith("step-") and path.suffix == ".json":
                    referenced.add(path)

    trace_root = root / "traces"
    candidates = set(trace_root.rglob("step-*.json")) if trace_root.is_dir() else set()
    candidates.update(referenced)
    traces = {}
    for path in sorted(p.resolve() for p in candidates if p.is_file()):
        identity = trace_identity(root, path)
        digest = sha256(path)
        if identity in traces:
            old = traces[identity]
            if old["sha256"] != digest:
                audit.append(f"conflicting duplicate trace identity: {identity}")
                identity = f"{identity}#{digest}"
            else:
                old["paths"].append(path)
                continue
        try:
            record = read(path)
            if not isinstance(record, dict):
                audit.append(f"missing usage receipt: {path.relative_to(root)}")
                continue
            trace_task = path.relative_to(root / "traces").parts[0]
            if not isinstance(record.get("usage"), dict) or not record.get("usage"):
                if validated_replay(root, path, record):
                    replay_skipped += 1
                    continue
                audit.append(f"missing usage receipt: {path.relative_to(root)}")
                continue
            counts = usage(record)
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            audit.append(f"unreadable step receipt {path.relative_to(root)} ({type(exc).__name__})")
            continue
        traces[identity] = {
            "path": path,
            "paths": [path],
            "sha256": digest,
            "owner": trace_owner(root, path),
            "usage": counts,
        }
    return traces, audit, replay_skipped


def collect_plans(root, tasks, audit):
    tokens = Counter()
    calls = 0
    for task in tasks:
        path = root / "plans" / f"{task}.json"
        try:
            record = read(path)
            if not isinstance(record, dict) or not isinstance(record.get("usage"), dict):
                raise ValueError("missing planning usage")
            tokens.update(usage(record))
            calls += 1
        except (OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            audit.append(f"{task}: missing or invalid shared-plan receipt ({type(exc).__name__})")
    return calls, tokens


def grade_panel(root, tasks, audit):
    rows = {task: {} for task in tasks}
    for task in tasks:
        for arm in ARMS:
            folder = root / arm / task
            result_path = folder / "result.json"
            result = result_read(result_path)
            if result is None:
                audit.append(f"{arm}/{task}: missing or invalid result.json")
                rows[task][arm] = {"result": None, "artifact_hashes": None, "grade": None,
                                   "grade_source": "missing", "grade_path": root / arm / "grader" / f"{task}.json"}
                continue
            hashes = actual_artifacts(folder, result)
            if hashes is None:
                audit.append(f"{arm}/{task}: delivery bytes do not exactly match result.files")
            grade_path = root / arm / "grader" / f"{task}.json"
            try:
                grade = read(grade_path)
                if not isinstance(grade, dict):
                    raise ValueError("grader receipt is not an object")
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
                grade = None
                audit.append(f"{arm}/{task}: missing or invalid existing grader receipt ({type(exc).__name__})")
            if grade is not None:
                if grade.get("task") not in (None, task):
                    audit.append(f"{arm}/{task}: grader task mismatch")
                    grade = None
                elif grade.get("execution") != result.get("status"):
                    audit.append(f"{arm}/{task}: grader/result status mismatch")
                    grade = None
                elif not isinstance(grade.get("artifact_sha256"), dict) or grade.get("artifact_sha256") != hashes:
                    audit.append(f"{arm}/{task}: grader receipt is not bound to exact current delivery bytes")
                    grade = None
                elif not isinstance(grade.get("grade_source"), str) or not grade.get("grade_source"):
                    audit.append(f"{arm}/{task}: grader receipt lacks grade_source")
                    grade = None
            rows[task][arm] = {"result": result, "artifact_hashes": hashes,
                               "grade": grade, "grade_source": grade.get("grade_source") if grade else "missing",
                               "grade_path": grade_path}

    for task in tasks:
        for arm in ARMS:
            row = rows[task][arm]
            source = row["grade_source"]
            if row["grade"] is not None and source in ARMS and source != arm:
                if not exact_same(rows[task], source, arm):
                    audit.append(f"{arm}/{task}: grade_source={source} is not status/whole-file identical")
                    row["grade"] = None
                elif normalized(row["grade"]) != normalized(rows[task][source]["grade"]):
                    audit.append(f"{arm}/{task}: reused grade differs from source lane {source}")
                    row["grade"] = None
    return rows


def normalized(grade):
    if not grade:
        return None
    value = finite_number(grade.get("normalized"))
    if value is None or value < 0 or value > 1:
        return None
    return value


def score_points(row):
    value = normalized(row.get("grade")) if row else None
    return None if value is None else value * 100


def weighted(rows, tasks, metadata, arm, weight_key):
    pairs = []
    for task in tasks:
        score = score_points(rows[task][arm])
        weight = finite_number(metadata[task].get(weight_key))
        if score is not None and weight is not None and weight >= 0:
            pairs.append((score, weight))
    total_weight = sum(weight for _, weight in pairs)
    return sum(score * weight for score, weight in pairs) / total_weight if total_weight > 0 else None


def pair_stats(rows, tasks, left, right, subset=None):
    selected = tasks if subset is None else [t for t in tasks if t in subset]
    deltas = []
    for task in selected:
        a, b = score_points(rows[task][left]), score_points(rows[task][right])
        if a is not None and b is not None:
            deltas.append(b - a)
    wins = sum(delta > 1e-9 for delta in deltas)
    losses = sum(delta < -1e-9 for delta in deltas)
    return {
        "n": len(deltas),
        "mean": sum(deltas) / len(deltas) if deltas else None,
        "wins": wins,
        "ties": len(deltas) - wins - losses,
        "losses": losses,
    }


def dispatch_tasks(root, rows, tasks, audit):
    dispatched = set()
    reused_counts = Counter()
    for task in tasks:
        d = rows[task]["D"]["result"]
        if not d:
            continue
        source = d.get("reused")
        d_trace_paths = set()
        for raw in trace_refs(d):
            path = safe_receipt_path(root, raw)
            if path and path.is_file():
                try:
                    rel = path.relative_to(root / "traces")
                except ValueError:
                    continue
                if len(rel.parts) >= 4 and rel.parts[0] == task and rel.parts[1] == "D" and path.name.startswith("step-"):
                    d_trace_paths.add(path)
        if source:
            reused_counts[str(source)] += 1
            if source in ("F", "S") and not exact_same(rows[task], source, "D"):
                audit.append(f"D/{task}: reused={source} fails exact same-task/status/bytes check")
            if source in ("F", "S") and not exact_same(rows[task], "S", "D"):
                audit.append(f"D/{task}: reused={source} fallback is not byte-aligned with S")
        # D-owned traces count a real attempt even when the final artifact fell back.
        if d_trace_paths:
            dispatched.add(task)
        elif not source:
            audit.append(f"D/{task}: no reused marker and no D-owned step trace; dispatch unknown")
    return dispatched, reused_counts


def audit_freeze(root, manifest, audit):
    for name, expected in (manifest.get("methods") or {}).items():
        path = root / "method" / name
        if not path.is_file() or sha256(path) != expected:
            audit.append(f"method freeze hash mismatch: {name}")
    inputs_root = REPO / "outputs/ov-full-data/task_files"
    for task, files in (manifest.get("inputs") or {}).items():
        for name, expected in files.items():
            path = inputs_root / task / name
            if not path.is_file() or path.is_symlink() or sha256(path) != expected:
                audit.append(f"frozen input hash mismatch: {task}/{name}")


def git_revision(path):
    if not path.is_dir():
        return "unavailable"
    proc = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=False)
    return proc.stdout.strip() if proc.returncode == 0 else "unavailable"


def fmt(value, digits=2):
    return "NA" if value is None else f"{value:.{digits}f}"


def usage_cost(traces):
    totals = {arm: Counter() for arm in (*ARMS, "unattributed")}
    calls = Counter()
    for item in traces.values():
        owner = item["owner"] if item["owner"] in totals else "unattributed"
        calls[owner] += 1
        totals[owner].update(item["usage"])
    def cost(counts):
        return sum(counts.get(key, 0) * rate for key, rate in RATES.items()) / 1_000_000
    return totals, calls, cost


def write_exclusive(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
        stream.flush()


def report(root, output, upstream):
    root, output, upstream = root.resolve(), output.resolve(), upstream.resolve()
    manifest_path = root / "manifest.json"
    manifest = read(manifest_path)
    tasks = list(manifest.get("tasks") or [])
    if not tasks or len(tasks) != len(set(tasks)):
        raise ValueError("manifest must contain a non-empty unique tasks list")
    if any(not re.fullmatch(r"officeval_\d{3}", task) for task in tasks):
        raise ValueError("manifest contains an invalid OfficeVal task id")
    metadata = {item.get("id"): item for item in manifest.get("metadata") or [] if isinstance(item, dict)}
    missing_metadata = set(tasks) - set(metadata)
    if missing_metadata:
        raise ValueError(f"manifest metadata missing task(s): {', '.join(sorted(missing_metadata))}")
    for arm in ARMS:
        if not (root / arm).is_dir():
            raise FileNotFoundError(root / arm)
    audit = []
    audit_freeze(root, manifest, audit)
    rows = grade_panel(root, tasks, audit)
    missing_grades = [f"{arm}/{task}" for task in tasks for arm in ARMS if rows[task][arm]["grade"] is None]
    if missing_grades:
        raise RuntimeError("incomplete or unbound grader receipts; report not written: " + ", ".join(missing_grades[:20]))
    traces, trace_audit, replay_skipped = collect_traces(root, rows)
    audit.extend(trace_audit)
    dispatched, reused_counts = dispatch_tasks(root, rows, tasks, audit)
    totals, calls, cost = usage_cost(traces)
    plan_calls, plan_tokens = collect_plans(root, tasks, audit)
    receipt_paths = {}
    for task in tasks:
        for arm in ARMS:
            path = rows[task][arm]["grade_path"]
            if rows[task][arm]["grade"] is not None:
                receipt_paths[arm, task] = Path(os.path.relpath(path, output.parent)).as_posix()

    lines = [
        f"# OfficeVal HG report: {root.name}", "",
        "This report is a receipt-only analysis of frozen results. It does not call a model.",
        f"Tasks: {len(tasks)}. Manifest SHA-256: `{sha256(manifest_path)}`. Dataset revision: `{manifest.get('dataset_revision', 'NA')}`. Model: `{manifest.get('model', 'NA')}`. Upstream code revision: `{git_revision(upstream)}`.",
        "Scores are official normalized results multiplied by 100; `NA` means no valid grade, not zero.",
        "This report reads existing grader receipts only; it never overwrites receipts or starts a grader. A receipt is accepted only when its task, status, grade_source, and complete filename-to-byte-SHA256 map match the current result.", "",
        "## Per-task scores", "",
        "|Task|F|B|G|S|D|F→B|G−B|S−F|D−S|D reused|Grader receipts|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for task in tasks:
        cells = [fmt(score_points(rows[task][a])) for a in ARMS]
        delta = []
        for left, right, _label in PAIRS:
            a, b = score_points(rows[task][left]), score_points(rows[task][right])
            delta.append("NA" if a is None or b is None else f"{b-a:+.2f}")
        d_result = rows[task]["D"]["result"]
        reused = d_result.get("reused") if d_result else "missing"
        receipt_cell = ", ".join(f"[{a}]({receipt_paths[a, task]})" for a in ARMS if (a, task) in receipt_paths)
        lines.append(f"|{task}|{'|'.join(cells)}|{'|'.join(delta)}|{reused or 'no'}|{receipt_cell or 'NA'}|")

    lines += ["", "## Route summaries", "", "|Arm|Scored|Mean /100|Human-time weighted /100|Price weighted /100|No submission|NA score|Missing receipt|Unique traced calls|Estimated API cost|", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in ARMS:
        vals = [score_points(rows[t][arm]) for t in tasks]
        available = [v for v in vals if v is not None]
        no_submission = sum(bool(rows[t][arm]["result"] and rows[t][arm]["result"]["status"] == "no_submission") for t in tasks)
        na_scores = sum(rows[t][arm]["grade"] is not None and normalized(rows[t][arm]["grade"]) is None for t in tasks)
        missing = sum(rows[t][arm]["grade"] is None for t in tasks)
        lines.append(f"|{arm}|{len(available)}/{len(tasks)}|{fmt(sum(available)/len(available) if available else None)}|{fmt(weighted(rows,tasks,metadata,arm,'human_labor_time'))}|{fmt(weighted(rows,tasks,metadata,arm,'task_price_proxy'))}|{no_submission}|{na_scores}|{missing}|{calls[arm]}|{fmt(cost(totals[arm]),4)}|")

    lines += ["", "## Paired differences", "", "|Comparison (right minus left)|Paired|Mean pp|Win/Tie/Loss|", "|---|---:|---:|---|"]
    for left, right, label in PAIRS:
        stats = pair_stats(rows, tasks, left, right)
        lines.append(f"|{label}|{stats['n']}|{fmt(stats['mean'],2)}|{stats['wins']}/{stats['ties']}/{stats['losses']}|")
    dispatched_stats = pair_stats(rows, tasks, "S", "D", dispatched)
    conditional = "not estimable" if not dispatched else f"{dispatched_stats['n']} paired; {fmt(dispatched_stats['mean'])} pp; {dispatched_stats['wins']}/{dispatched_stats['ties']}/{dispatched_stats['losses']}"
    lines += ["", f"Actual D dispatch denominator: {len(dispatched)}/{len(tasks)} tasks with a D-owned step receipt. Conditional D−S: {conditional}.",
              "D reuse markers are checked against the named lane and S's status/complete output-byte hashes. A D-owned step trace counts an actual attempt even when its proposal was rejected and the result fell back to reused bytes.",
              f"D reuse markers: {', '.join(f'{k}={v}' for k,v in sorted(reused_counts.items())) or 'none'}.", "",
              "## Trace billing", "",
              "Usage is aggregated from real author `traces/**/step-*.json` records, deduplicated by task/trace-id/step identity. G replay records are excluded only after verifying they point to B and have identical code, candidate hashes, and final files. Shared planning calls are itemized separately. Rates follow `officeval_wo02_record.RATES`; estimates are not provider invoices.",
              f"Author calls: {sum(calls[a] for a in ARMS)}; estimated cost: {fmt(sum(cost(totals[a]) for a in ARMS),4)}. Shared planning calls: {plan_calls}; estimated cost: {fmt(cost(plan_tokens),4)}. All calls: {sum(calls[a] for a in ARMS) + plan_calls}; estimated cost: {fmt(sum(cost(totals[a]) for a in ARMS) + cost(plan_tokens),4)}.",
              f"G offline replay records verified and skipped from billing: {replay_skipped}.",
              f"Unique author trace records: {len(traces)}. Unattributed trace cost: {fmt(cost(totals['unattributed']),4)}.",
              "|Trace owner|Unique calls|Cache-hit tokens|Cache-miss tokens|Output tokens|Estimated cost|", "|---|---:|---:|---:|---:|---:|"]
    for arm in (*ARMS, "unattributed"):
        item = totals[arm]
        lines.append(f"|{arm}|{calls[arm]}|{item['hit']}|{item['miss']}|{item['out']}|{fmt(cost(item),4)}|")

    lines += ["", "## Audit", "", f"Audit findings: {len(audit)}."]
    if audit:
        lines.extend(f"- {entry}" for entry in audit)
    else:
        lines.append("- No missing results, trace receipts, delivery-hash mismatches, or reuse-marker inconsistencies observed.")
    na_tasks = [task for task in tasks if any(normalized(rows[task][arm]["grade"]) is None for arm in ARMS)]
    if na_tasks:
        lines += ["", "Tasks with one or more NA scores: " + ", ".join(na_tasks) + ". Existing grader receipts remain present; NA is not converted to zero."]
    lines += ["", f"Existing grader receipts are linked above from `{root.name}/<arm>/grader/<task>.json`; they were not modified.", ""]
    write_exclusive(output, "\n".join(lines))
    return output, root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="frozen HG run root")
    parser.add_argument("output", type=Path, help="new Markdown report path; existing files are never overwritten")
    parser.add_argument("--upstream", type=Path, default=DEFAULT_UPSTREAM)
    args = parser.parse_args()
    output, root = report(args.root, args.output, args.upstream)
    print(f"report={output}")
    print(f"grader_receipts=read-only:{root}")


if __name__ == "__main__":
    main()
