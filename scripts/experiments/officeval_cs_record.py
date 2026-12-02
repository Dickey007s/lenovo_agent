"""Grade immutable CS-01 deliveries and produce a paired Markdown record."""

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
from statistics import mean
from urllib.parse import quote

from officeval_hg_report import actual_artifacts, safe_receipt_path, trace_refs
from officeval_rg_grade import grade_new, parent_dir, read, result_ready, reused_grade
from officeval_wo02_record import price, usage


UPSTREAM = Path(__file__).resolve().parents[2] / "outputs/officeval-full-20261123/upstream"
ARMS = ("seed", "C", "D")


def verified(folder):
    result = result_ready(folder / "result.json")
    if result is None:
        raise ValueError(f"incomplete result: {folder}")
    mapping = actual_artifacts(folder, result)
    if mapping is None or mapping != result["files"]:
        raise ValueError(f"delivery inventory or SHA-256 mismatch: {folder}")
    if (result["status"] == "no_submission" and mapping or
            result["status"] == "submitted" and not mapping):
        raise ValueError(f"status inconsistent with inventory: {folder}")
    return result, mapping


def checked(grade, task, status):
    if grade.get("task") != task or grade.get("execution") != status or "normalized" not in grade:
        raise ValueError(f"grade task/status mismatch: {task}")
    number = grade["normalized"]
    if number is not None and (isinstance(number, bool) or not isinstance(number, (int, float))
                               or not math.isfinite(number) or not 0 <= number <= 1):
        raise ValueError(f"invalid normalized score: {task}")
    return None if number is None else 100 * number


def arm_grade(root, arm, task, seed, reference, parent_grade, upstream):
    folder = root / arm / task
    result, hashes = verified(folder)
    gradefile = root / arm / "grader" / f"{task}.json"
    binding = {"task": task, "execution": result["status"], "artifact_sha256": hashes}
    if gradefile.exists():
        grade = read(gradefile)
        if grade.get("cs_binding") != binding:
            raise ValueError(f"existing grade not bound to these exact bytes: {gradefile}")
    else:
        if result["status"] == seed["status"] and hashes == reference:
            grade = reused_grade(parent_grade, task, result["status"], arm, "byte-identical-to-seed", hashes)
        else:
            grade = grade_new(task, result, folder, upstream)
        checked(grade, task, result["status"])
        grade["cs_binding"] = binding
        gradefile.parent.mkdir(parents=True, exist_ok=True)
        with gradefile.open("x", encoding="utf-8") as stream:
            json.dump(grade, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
    return result, checked(grade, task, result["status"]), gradefile, grade


def link(path, output, label):
    relative = Path(os.path.relpath(path, output.parent)).as_posix()
    return f"[{label}]({quote(relative, safe='/._-')})"


def fmt(value):
    return "NA" if value is None else f"{value:.2f}"


def summarize(lines, tasks, scores, title):
    lines.extend(["", f"## {title}", "", "|路线|有分/总数|均分 /100|缺分|", "|---|---:|---:|---|"])
    for arm in ARMS:
        valid = [scores[t, arm] for t in tasks if scores[t, arm] is not None]
        missing = ", ".join(t[-3:] for t in tasks if scores[t, arm] is None)
        lines.append(f"|{arm}|{len(valid)}/{len(tasks)}|{fmt(mean(valid) if valid else None)}|{missing or '无'}|")
    lines.extend(["", "|配对比较|同题有效对|均分差（百分点）|胜/平/负|", "|---|---:|---:|---|"])
    for left, right in (("seed", "C"), ("seed", "D"), ("C", "D")):
        delta = [scores[t, right] - scores[t, left] for t in tasks
                 if scores[t, left] is not None and scores[t, right] is not None]
        w = sum(d > 1e-10 for d in delta)
        l = sum(d < -1e-10 for d in delta)
        lines.append(f"|{right} − {left}|{len(delta)}|{fmt(mean(delta) if delta else None)}|{w}/{len(delta)-w-l}/{l}|")


def record(root, output, upstream):
    root, output = root.resolve(), output.resolve()
    if output.exists():
        raise FileExistsError(output)
    manifest = read(root / "manifest.json")
    tasks, seeds = manifest["tasks"], manifest["seed_arms"]
    parent = parent_dir(root, manifest["parent"])
    if (len(tasks) != 20 or len(set(tasks)) != 20 or set(tasks) != set(seeds)
            or not set(seeds.values()) <= {"B", "S"}
            or tasks != read(parent / "manifest.json")["tasks"]):
        raise ValueError("invalid panel or seed provenance")
    label="CS-02（修正执行器）" if manifest.get("recovery_parent") else "CS-02" if manifest.get("structured_binding") else "CS-01"
    lines = [f"# {label}：逐题官方评分与用量", "", "分数按官方归一化值乘 100；NA 不计零。"
             "同题、同状态、完整文件名及逐文件 SHA-256 一致才沿用父交件评分。", "",
             link(root / "manifest.json", output, "本轮冻结清单") + " · " +
             link(parent / "manifest.json", output, "父实验清单"), "",
             "|题号|seed 路线|seed 分|C 分|D 分|", "|---|---|---:|---:|---:|"]
    active = manifest["active_tasks"]
    if len(set(active)) != 3 or len(active) != 3 or not set(active) <= set(tasks):
        raise ValueError("invalid frozen active subset")
    scores, step_sets, errors = {}, {"C": set(), "D": set()}, []
    for task in tasks:
        a = seeds[task]
        seed, hashes = verified(parent / a / task)
        seed_file = parent / a / "grader" / f"{task}.json"
        original = read(seed_file)
        recorded = original.get("artifact_sha256", original.get("reuse_receipt", {}).get("artifact_sha256"))
        if recorded != hashes:
            raise ValueError(f"seed grade hashes disagree: {task}")
        scores[task, "seed"] = checked(original, task, seed["status"])
        cells = [link(seed_file, output, fmt(scores[task, "seed"]))]
        for arm in ("C", "D"):
            result, score, path, grade = arm_grade(root, arm, task, seed, hashes, original, upstream)
            scores[task, arm] = score
            cells.append(link(path, output, fmt(score)))
            if score is None:
                errors.append(f"{task}/{arm}: {grade.get('grade_error') or '官方分缺失'}")
            refs = trace_refs(result)
            if len(refs) != len(result["steps"]):
                raise ValueError(f"invalid step reference: {task}/{arm}")
            for ref in refs:
                step = safe_receipt_path(root, ref)
                if step is None or not step.is_file():
                    raise ValueError(f"missing step: {task}/{arm}/{ref}")
                step_sets[arm].add(step)
        lines.append("|" + "|".join([task[-3:], a, *cells]) + "|")
    summarize(lines, tasks, scores, "冻结全板（含沿用 seed）")
    summarize(lines, active, scores, "冻结触发子集（含提案未采用）：" + "、".join(t[-3:] for t in active))
    lines.extend(["", "## 新增用量", "", "|路线|逻辑步骤|复用旧响应|本次有用量回执|本次命中/未命中/输出 token|新增估价（元）|",
                  "|---|---:|---:|---:|---|---:|"])
    for arm, paths in (*step_sets.items(), ("跨路线去重", set.union(*step_sets.values()))):
        total, count, reused = Counter(hit=0, miss=0, out=0), 0, 0
        for path in paths:
            step = read(path)
            if step.get("new_response") is False:
                reused+=1
                continue
            raw = step.get("usage") or step.get("token_usage")
            if isinstance(raw, dict) and all(raw.get(key) is not None for key in
                    ("prompt_cache_hit_tokens", "prompt_cache_miss_tokens", "completion_tokens")):
                total.update(usage(step))
                count += 1
        lines.append(f"|{arm}|{len(paths)}|{reused}|{count}|{total['hit']}/{total['miss']}/{total['out']}|{price(total):.4f}|")
    lines += ["", "估价按每百万命中/未命中/输出 token 0.15/4.5/13.5 元，不是账单。"
              "只计本轮有用量回执的步骤；不含历史 seed、评分成本或缺失回执。", ""]
    if errors:
        lines.extend(["## 缺分原因", ""] + ["- " + e for e in errors])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--upstream", type=Path, default=UPSTREAM)
    args = parser.parse_args()
    record(args.root, args.output, args.upstream)
