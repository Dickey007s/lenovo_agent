"""Record the frozen four-arm WO-02 experiment without starting any calls.

The recorder is intentionally a receipt reader.  It treats an official
``no_submission`` as a scored zero, but keeps missing infrastructure evidence
as ``NA`` so an unavailable run cannot silently become a bad result.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


ARMS = ("B", "S", "R", "D")
RATES = {"hit": 0.15, "miss": 4.5, "out": 13.5}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def clean(value):
    return " ".join(str(value).split()).replace("|", "\\|")


def score(grade, result):
    if not grade or result.get("status")=="infrastructure_error":
        return None, "missing"
    value = grade.get("normalized")
    if value is not None:
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None, "missing"
        return value, "zero" if value == 0 else "scored"
    if result.get("status") == grade.get("execution") == "no_submission":
        return 0.0, "zero"
    return None, "missing"


def usage(record):
    value = record.get("usage") or record.get("token_usage") or record
    return {key: int(value.get(name, 0) or 0) for key, name in (
        ("hit", "prompt_cache_hit_tokens"),
        ("miss", "prompt_cache_miss_tokens"),
        ("out", "completion_tokens"),
    )}


def add_usage(target, source):
    for key in RATES:
        target[key] += source[key]


def price(tokens):
    return sum(tokens[key] * RATES[key] for key in RATES) / 1_000_000


def resolve_under(root, value):
    path = (root / str(value)).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    return path


def expected_files(contract, result):
    declared = result.get("expected_files") or contract.get("expected_files") or contract.get("files")
    if isinstance(declared, dict):
        return list(declared)
    if isinstance(declared, list):
        return [str(item.get("name", item)) if isinstance(item, dict) else str(item) for item in declared]
    units = contract.get("units") or []
    names = []
    for unit in units:
        base = unit.get("name") if isinstance(unit, dict) else None
        if isinstance(base, str) and ("." in base or "/" in base or "\\" in base):
            names.append(base.replace("\\", "/").split("/")[-1])
    return names


def independent(contract):
    return contract["kind"]=="independent"


def collect_arm(root, arm, tasks, contracts):
    rows = {}
    tokens = Counter()
    receipt_paths = []
    audit = []
    grader_dir = root / arm / "grader"
    for task in tasks:
        folder = root / arm / task
        result_path = folder / "result.json"
        grade_path = grader_dir / (task + ".json")
        result = read_json(result_path) if result_path.is_file() else {}
        grade = read_json(grade_path) if grade_path.is_file() else {}
        value, state = score(grade, result)
        files = result.get("files") or {}
        hash_errors = []
        for name, expected in files.items():
            candidates = [folder / "delivery" / name]
            actual = next((path for path in candidates if path.is_file()), None)
            if actual is None or (expected and sha256(actual) != expected):
                hash_errors.append(str(name))
        declared = expected_files(contracts.get(task, {}), result)
        owned = list(files) if isinstance(files, dict) else []
        if set(owned)!={p.name for p in (folder/"delivery").glob("*")} or set(owned)-set(declared):
            audit.append(f"{arm}/{task}: unexpected or unregistered delivery")
        if not result_path.is_file() or not grade_path.is_file():
            audit.append(f"{arm}/{task}: missing result or grading receipt")
        if grade_path.is_file() and grade.get("task") not in (None, task):
            audit.append(f"{arm}/{task}: grader task mismatch")
        if result_path.is_file() and grade_path.is_file() and grade.get("execution") not in (None, result.get("status")):
            audit.append(f"{arm}/{task}: grader/result execution mismatch")
        if hash_errors:
            audit.append(f"{arm}/{task}: delivery hash mismatch: {', '.join(hash_errors)}")

        steps = result.get("steps") or []
        if not steps:
            steps = [str(path.relative_to(root)) for path in sorted(folder.glob("step-*.json"))]
        resolved_steps = []
        for item in steps:
            raw = item.get("path") if isinstance(item, dict) else item
            path = resolve_under(root, raw)
            if path is None or not path.is_file():
                audit.append(f"{arm}/{task}: missing receipt {raw}")
                continue
            resolved_steps.append(path)
            receipt_paths.append(path)
            try:
                add_usage(tokens, usage(read_json(path)))
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                audit.append(f"{arm}/{task}: unreadable receipt {raw} ({type(exc).__name__})")
        rows[task] = {
            "score": value,
            "state": state,
            "status": result.get("status", "missing"),
            "dim1": (grade.get("official") or {}).get("dim1_pass"),
            "files": owned,
            "expected": declared,
            "valid": bool(result.get("valid", False)),
            "complete": bool(result.get("complete", False)),
            "hash_errors": hash_errors,
            "steps": [str(path.relative_to(root)) for path in resolved_steps],
            "events": result.get("events") or [],
        }
    return rows, tokens, receipt_paths, audit


def mean(values):
    return sum(values) / len(values) if values else None


def fmt(value, percent=True):
    if value is None:
        return "NA"
    return f"{value * 100:.2f}" if percent else f"{value:.4f}"


def pair(rows, left, right, tasks):
    deltas = [rows[right][task]["score"] - rows[left][task]["score"]
              for task in tasks if rows[left][task]["score"] is not None and rows[right][task]["score"] is not None]
    wins = sum(delta > 0 for delta in deltas)
    losses = sum(delta < 0 for delta in deltas)
    return len(deltas), mean(deltas), (wins, len(deltas) - wins - losses, losses)


def main(root, output):
    root = root.resolve()
    manifest = read_json(root / "manifest.json")
    tasks = list(manifest.get("tasks") or [])
    contracts = manifest.get("contracts") or {}
    metadata = {item.get("id"): item for item in manifest.get("metadata") or []}
    arms = {}
    all_paths = set()
    audit = []
    for name,h in manifest["methods"].items():
        if sha256(root/"method"/name)!=h:
            audit.append(f"method hash mismatch: {name}")
    for k,inputs in manifest["inputs"].items():
        for name,h in inputs.items():
            if sha256(Path("outputs/ov-full-data/task_files")/k/name)!=h:
                audit.append(f"source hash mismatch: {k}/{name}")
    for arm in ARMS:
        local=read_json(root/arm/"manifest.json")
        assert {k:v for k,v in local.items() if k!="arm"}==manifest
        arms[arm], tokens, paths, errors = collect_arm(root, arm, tasks, contracts)
        all_paths.update(path.resolve() for path in paths)
        audit.extend(errors)

    # Include trace rows even when a producer forgot to repeat a receipt in its
    # result.steps list; policy accounting above still follows the declared list.
    trace_paths = sorted((root / "traces").rglob("step-*.json")) if (root / "traces").is_dir() else []
    all_paths.update(path.resolve() for path in trace_paths if path.is_file())
    actual_unique = [path for path in sorted(all_paths) if path.is_file()]
    unique_tokens = Counter()
    for path in actual_unique:
        try:
            add_usage(unique_tokens, usage(read_json(path)))
        except (OSError, ValueError, json.JSONDecodeError):
            audit.append(f"unreadable unique receipt: {path.relative_to(root)}")

    lines = [
        f"# WO-02：四路线 OfficeVal 20 项结果记录（{root.name}）", "",
        "本报告只读取冻结清单、四路线结果、官方 grader 与付款回执；不启动模型或评分器。",
        "`no_submission` 且 grader 的 normalized 为空按合法零分记录；缺少 grader、回执或基础设施证据保留为 `NA`，不充当零分。",
        f"任务数：{len(tasks)}；[原始材料](../../outputs/{root.name})；清单哈希：`{sha256(root / 'manifest.json')}`", "",
        "## 每题四路线", "",
        "|任务|类型/理由|B 分|S 分|R 分|D 分|B 文件/预期|S 文件/预期|R 文件/预期|D 文件/预期|状态（缺失/零分）|", "|---|---|---:|---:|---:|---:|---|---|---|---|---|",
    ]
    for task in tasks:
        contract = contracts.get(task, {})
        label = f"{contract.get('kind', 'NA')} / {contract.get('reason', 'NA')}"
        cells = [fmt(arms[arm][task]["score"]) for arm in ARMS]
        ownership = [f"{len(arms[arm][task]['files'])}/{len(arms[arm][task]['expected'])}" for arm in ARMS]
        def zero_reason(r):
            if r["state"]=="missing":return "NA"
            if r["status"]=="no_submission":return "无合格文件"
            if not r["complete"]:return "缺件且零分"
            if not r["dim1"]:return "齐件但未过可用性"
            return "可用但任务得零"
        states = [f"{arm}:{zero_reason(arms[arm][task])}" for arm in ARMS if arms[arm][task]["state"] in ("missing", "zero")]
        lines.append(f"|{clean(task)}|{clean(label)}|{'|'.join(cells)}|{'|'.join(ownership)}|{', '.join(states) or '无'}|")

    lines += ["", "## 均值与加权分", "", "|路线|可评分题|均值 /100|工时加权 /100|价格加权 /100|合法零分|缺失 NA|有效交件|通过 dim1|", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for arm in ARMS:
        available = [task for task in tasks if arms[arm][task]["score"] is not None]
        vals = [arms[arm][task]["score"] for task in available]
        def weighted(field):
            denom = sum(float(metadata.get(task, {}).get(field, 0) or 0) for task in available)
            return sum(arms[arm][task]["score"] * float(metadata.get(task, {}).get(field, 0) or 0) for task in available) / denom if denom else None
        rows = [arms[arm][task] for task in tasks]
        lines.append(f"|{arm}|{len(available)}/{len(tasks)}|{fmt(mean(vals))}|{fmt(weighted('human_labor_time'))}|{fmt(weighted('task_price_proxy'))}|{sum(r['state']=='zero' for r in rows)}|{sum(r['state']=='missing' for r in rows)}|{sum(r['complete'] for r in rows)}|{sum(r['dim1'] is True for r in rows)}|")

    lines += ["", "## 配对差值（后者减前者）", "", "|比较|匹配题|均值差 /百分点|胜/平/负|", "|---|---:|---:|---|"]
    for left, right in (("B", "S"), ("S", "R"), ("S", "D"), ("B", "R"), ("B", "D"), ("R", "D")):
        count, delta, wtl = pair(arms, left, right, tasks)
        delta_text = "NA" if delta is None else f"{delta * 100:+.2f}"
        lines.append(f"|{right} − {left}|{count}|{delta_text}|{wtl[0]}/{wtl[1]}/{wtl[2]}|")

    lines += ["", "## 路线分层", "", "|路线|独立任务均值 /100|共享 S 任务均值 /100|独立题数|共享题数|", "|---|---:|---:|---:|---:|"]
    for arm in ARMS:
        indep = [arms[arm][task]["score"] for task in tasks if independent(contracts.get(task, {})) and arms[arm][task]["score"] is not None]
        shared = [arms[arm][task]["score"] for task in tasks if not independent(contracts.get(task, {})) and arms[arm][task]["score"] is not None]
        lines.append(f"|{arm}|{fmt(mean(indep))}|{fmt(mean(shared))}|{len(indep)}|{len(shared)}|")

    active=[t for t in tasks if independent(contracts[t])]
    lines+=["","|仅实际开放独立写的题|可配对|均分差|胜/平/负|","|---|---:|---:|---|"]
    for l,r in (("S","R"),("S","D"),("R","D")):
        n,d,wtl=pair(arms,l,r,active)
        lines.append(f"|{r} − {l}|{n}|{fmt(d)}|{'/'.join(map(str,wtl))}|")
    for t in set(tasks)-set(active):
        for a in ("R","D"):
            if arms[a][t]["steps"]!=arms["S"][t]["steps"] or read_json(root/a/t/"result.json")["files"]!=read_json(root/"S"/t/"result.json")["files"]:
                audit.append(f"{a}/{t}: reused delivery/trajectory differs")

    lines += ["", "## 调用、用量与哈希审计", "", f"全局实际唯一 receipt：{len(actual_unique)}；含 traces：{len(trace_paths)}；唯一回执估价：{price(unique_tokens):.4f} 元。", "", "|路线|steps 中调用|命中/未命中/输出 token|估价（元）|", "|---|---:|---|---:|"]
    for arm in ARMS:
        paths = {path for task in tasks for path in arms[arm][task]["steps"]}
        totals = Counter()
        for rel in paths:
            path = root / rel
            if path.is_file():
                add_usage(totals, usage(read_json(path)))
        lines.append(f"|{arm}|{len(paths)}|{totals['hit']}/{totals['miss']}/{totals['out']}|{price(totals):.4f}|")
    lines += ["", f"manifest/delivery 哈希审计：{'通过（无错误）' if not audit else f'{len(audit)} 项需复核'}。交件哈希由各 `result.json.files` 与本地 delivery/name/files 候选逐项核对。", "", "## 审计问题"]
    lines.extend(f"- {clean(item)}" for item in audit[:200])
    if not audit:
        lines.append("- 无。")
    lines += ["", f"[原始运行目录](../../outputs/{root.name})：各路线的结果、steps、grader 与 traces 均保留。估价按历史统一单价折算，不是账单。", ""]
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.root, args.output)
