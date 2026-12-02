"""Write an auditable two-arm ownership experiment ledger.

This is deliberately a reader of frozen receipts.  It never starts a run or
loads the grader implementation.  DOCX checks are bounded structural checks;
they are not a claim that the requested business edit is correct.
"""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree


ARMS = ("S", "D")
RATES = {"hit": 0.15, "miss": 4.5, "out": 13.5}
MAX_MEMBER = 16 * 1024 * 1024
MAX_XML = 24 * 1024 * 1024
MAX_TEXT = 4 * 1024 * 1024
MAX_NODES = 200_000


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def clean(value):
    return " ".join(str(value).split()).replace("|", "\\|")


def number(value):
    return "NA" if value is None else str(value)


def money(usage):
    return sum(usage[k] * RATES[k] for k in RATES) / 1_000_000


def usage_from(record):
    usage = record.get("usage") or {}
    return {k: int(usage.get(name, 0) or 0) for k, name in (
        ("hit", "prompt_cache_hit_tokens"),
        ("miss", "prompt_cache_miss_tokens"),
        ("out", "completion_tokens"),
    )}


def add_usage(dst, src):
    for key in RATES:
        dst[key] += src[key]


def bounded_docx(path):
    """Extract body text with zip/XML bounds and no external-resource access."""
    result = {"path": str(path), "bounded": True, "available": path.is_file()}
    if not path.is_file():
        result["reason"] = "input not found"
        return result
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_XML or info.compress_size > MAX_MEMBER:
                raise ValueError("document.xml exceeds bounded size")
            raw = archive.read(info)
        if len(raw) > MAX_XML:
            raise ValueError("document.xml read exceeds bounded size")
        root = ElementTree.fromstring(raw)
        nodes = list(root.iter())
        if len(nodes) > MAX_NODES:
            raise ValueError("XML node bound exceeded")
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        texts = [node.text or "" for node in root.iter(w+"t")]
        body = "".join(texts)
        if len(body) > MAX_TEXT:
            raise ValueError("body text bound exceeded")
        paragraphs = []
        for paragraph in root.iter(w+"p"):
            paragraphs.append("".join(node.text or "" for node in paragraph.iter(w+"t")))
        result.update(text_sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
                      text_chars=len(body), text_nodes=len(texts),
                      paragraphs=len(paragraphs), paragraph_text_sha256=hashlib.sha256(
                          "\n".join(paragraphs).encode("utf-8")).hexdigest())
    except (OSError, KeyError, ValueError, zipfile.BadZipFile, ElementTree.ParseError) as exc:
        result.update(bounded=False, reason=type(exc).__name__ + ": " + str(exc))
    return result


def locate_input(root, task, filename):
    candidates = [
        root / "inputs" / task / filename,
        root / "task_files" / task / filename,
        Path("outputs/ov-full-data/task_files") / task / filename,
        Path("outputs/officeval-full-20261123/hf-cache/hub/datasets--baidu-frontier-research--OmegaUse-OfficeVal/snapshots/cd6ba6d8fb83b3fb551e24eebc20e1fb0bd154a5/task_files") / task / filename,
    ]
    return next((p for p in candidates if p.is_file()), None)


def task_meta(task):
    path = Path("outputs/officeval-full-20261123/upstream/data/tasks") / (task + ".json")
    return read_json(path) if path.is_file() else {}


def collect(root, manifest, arm, tasks):
    grades = root / arm / "grader"
    rows, usage_total, logical_usage_total = [], {k: 0 for k in RATES}, {k: 0 for k in RATES}
    for task in tasks:
        folder = root / arm / task
        result = read_json(folder / "result.json")
        grade_path = grades / (task + ".json")
        grade = read_json(grade_path) if grade_path.is_file() else {}
        assert grade.get("task")==task and grade.get("execution")==result["status"]
        declared = manifest.get("units", {}).get(task, [])
        actual_files = result.get("files", {}) or {}
        hash_errors = []
        for name, digest in actual_files.items():
            delivered = folder / "delivery" / name
            if not delivered.is_file() or sha256(delivered) != digest:
                hash_errors.append(name)
        owned_present = [name for name in declared if name in actual_files]
        steps = sorted(folder.glob("unit-*/step-*.json"))
        physical = {k: 0 for k in RATES}
        failures = list(result.get("errors", []))
        assert not hash_errors and set(actual_files)=={p.name for p in (folder/"delivery").iterdir()}
        for step in steps:
            record = read_json(step)
            add_usage(physical, usage_from(record))
            if record.get("rc") not in (None, 0):
                failures.append(f"{step.relative_to(folder)} rc={record.get('rc')}")
        reuse = sorted(folder.glob("unit-*/reuse.json")) + sorted(folder.glob("reuse.json"))
        logical_calls = len(steps)
        logical_usage = dict(physical)
        reuse_notes = []
        for receipt in reuse:
            item = read_json(receipt)
            origin=root/item["origin"]
            assert origin.resolve().is_relative_to(root)
            for name,h in item["sha256"].items():
                assert sha256(origin/name)==h
                if name.startswith("step-"):
                    logical_calls += 1
                    add_usage(logical_usage,usage_from(read_json(origin/name)))
            writer=origin/"receipt.json"
            if writer.exists():
                rec=read_json(writer)
                if rec["received"]:
                    assert actual_files[rec["owned"]]==rec["offered"][rec["owned"]]
            reuse_notes.append(str(receipt.relative_to(folder)))
        for key in RATES:
            usage_total[key] += physical[key]
            logical_usage_total[key] += logical_usage[key]
        outputs = [name for name in actual_files if name.lower().endswith(".docx")]
        owned_docx = [name for name in declared if name.lower().endswith(".docx")]
        preservation = []
        pairs = [(name, name, "exact") for name in owned_docx if name in outputs]
        if not pairs and len(owned_docx) == len(outputs) and outputs:
            pairs = list(zip(owned_docx, outputs, ["positional fallback"] * len(outputs)))
        for input_name, output_name, pairing in pairs:
            source = locate_input(root, task, input_name)
            assert source and sha256(source)==manifest["inputs"][task][input_name]
            target = folder / "delivery" / output_name
            left = bounded_docx(source) if source else {"available": False, "reason": "source not found"}
            right = bounded_docx(target)
            preservation.append({"input": input_name, "output": output_name, "pairing": pairing,
                                 "unchanged_bytes":sha256(source)==sha256(target),
                                 "input_facts": left, "output_facts": right,
                                 "body_text_equal": bool(left.get("bounded") and right.get("bounded") and
                                                          left.get("text_sha256") == right.get("text_sha256")),
                                 "paragraph_text_equal": bool(left.get("bounded") and right.get("bounded") and
                                                               left.get("paragraph_text_sha256") == right.get("paragraph_text_sha256"))})
        rows.append({"task": task, "status": result.get("status", "missing"),
                     "official_score": (grade.get("official") or {}).get("total_score"),
                     "official_max": (grade.get("official") or {}).get("max_score"),
                     "normalized": grade.get("normalized"),
                     "dim1": (grade.get("official") or {}).get("dim1_pass"),
                     "files": len(actual_files), "owned_present": len(owned_present),
                     "owned_total": len(declared), "hash_errors": hash_errors,
                     "physical_calls": len(steps), "logical_calls": logical_calls,
                     "usage": physical, "logical_usage": logical_usage,
                     "failures": failures, "reuse": reuse_notes, "preservation": preservation})
    return rows, usage_total, logical_usage_total


def main(root, md_output):
    root = root.resolve()
    manifest = read_json(root / "manifest.json")
    assert all(sha256(root/"method"/name)==h for name,h in manifest["method"].items())
    tasks = manifest["tasks"]
    reports = {}
    for arm in ARMS:
        reports[arm] = collect(root, manifest, arm, tasks)
    lines = [f"# OfficeVal ownership record | {root.name}", "",
             "本表只读取冻结的 `manifest.json`、结果、交件哈希、writer 回执和独立 grader JSON；不启动实验，也不读取 grader 实现。",
             "DOCX 保真项在有界 ZIP/XML 读取后比较 `word/document.xml` 中全部 `w:t` 与段落文本。它只说明结构化正文是否保留，不证明业务准确性、格式正确性或用户满意度。", "",
             f"模型：`{manifest.get('model', 'NA')}` ；镜像：`{manifest.get('image', 'NA')}` ；任务：{len(tasks)}", "",
             "## Scores", "", "|task|arm|status|official score/max|normalized /100|dim1|files|owned coverage|physical calls|logical calls|reuse|", "|---|---|---|---:|---:|---|---:|---:|---:|---:|---|"]
    for arm in ARMS:
        for row in reports[arm][0]:
            score = "NA" if row["normalized"] is None else f"{100 * row['normalized']:.2f}"
            official = "NA" if row["official_score"] is None else f"{row['official_score']}/{row['official_max']}"
            lines.append(f"|{row['task']}|{arm}|{row['status']}|{official}|{score}|{row['dim1']}|{row['files']}|{row['owned_present']}/{row['owned_total']}|{row['physical_calls']}|{row['logical_calls']}|{clean(', '.join(row['reuse']) or 'none')}|")
    lines += ["", "## Calls and Usage", "", "|arm|physical calls|logical calls|physical hit/miss/out|logical hit/miss/out|physical estimate (CNY)|logical estimate (CNY)|", "|---|---:|---:|---|---|---:|---:"]
    for arm in ARMS:
        rows, physical, logical = reports[arm]
        lines.append(f"|{arm}|{sum(r['physical_calls'] for r in rows)}|{sum(r['logical_calls'] for r in rows)}|{physical['hit']}/{physical['miss']}/{physical['out']}|{logical['hit']}/{logical['miss']}/{logical['out']}|{money(physical):.4f}|{money(logical):.4f}|")
    lines += ["", "Rates are the previous trial estimate: 0.15 / 4.5 / 13.5 CNY per million cache-hit / uncached-input / output tokens. These are estimates, not invoices. Physical totals are unique receipts in this root; logical totals include reuse receipts and therefore reflect per-policy accounting.", "", "## Failures and Preservation", ""]
    for arm in ARMS:
        for row in reports[arm][0]:
            if row["failures"] or row["hash_errors"]:
                lines.append(f"- `{arm}/{row['task']}` failures: {clean('; '.join(row['failures']) or 'none')}; hash errors: {clean(', '.join(row['hash_errors']) or 'none')}")
            for item in row["preservation"]:
                lines.append(f"- `{arm}/{row['task']}` `{item['input']}` -> `{item['output']}` ({item['pairing']}): unchanged file bytes `{item['unchanged_bytes']}`, body text equal `{item['body_text_equal']}`, paragraph text equal `{item['paragraph_text_equal']}`; bounded input/output `{item['input_facts'].get('bounded')}/{item['output_facts'].get('bounded')}`.")
    lines += ["", "No preservation pair was inferred when names/counts did not support an exact or explicitly labelled positional pairing. A nonzero official score, dim1 result, or body-text match remains a narrow receipt, not proof of business correctness.", ""]
    md_output.parent.mkdir(parents=True, exist_ok=True)
    with md_output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("md_output", type=Path)
    args = parser.parse_args()
    main(args.root, args.md_output)
