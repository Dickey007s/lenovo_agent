"""Record the paired OfficeVal requirements-guidance experiment.

This is deliberately a reader, not a runner.  It validates the three arms,
joins them with the frozen PA parent, and writes an immutable Markdown/CSV
report.  Missing grades remain ``unknown``; an official ``no_submission`` is
scored as zero, matching the older OfficeVal recorders.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


ARMS = ("PA", "B", "S", "D")
NEW_ARMS = ("B", "S", "D")
RATES = {"hit": 0.15, "miss": 4.5, "out": 13.5}
PASS = {"pass", "passed", "success", "succeeded", "true", "ok", "accepted", "valid"}
FAIL = {"fail", "failed", "failure", "false", "rejected", "invalid", "error"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def clean(value):
    return " ".join(str(value).split()).replace("|", "\\|")


def usage(record):
    value = record.get("usage") or record.get("token_usage") or record
    return {k: int(value.get(name, 0) or 0) for k, name in (
        ("hit", "prompt_cache_hit_tokens"),
        ("miss", "prompt_cache_miss_tokens"),
        ("out", "completion_tokens"),
    )}


def price(tokens):
    return sum(tokens[k] * RATES[k] for k in RATES) / 1_000_000


def add(dst, src):
    for key in RATES:
        dst[key] += src[key]


def score(grade, result):
    if result.get("status") == "infrastructure_error":
        return None
    value = grade.get("normalized") if grade else None
    if value is not None:
        return float(value) * 100
    if grade and grade.get("execution") == "no_submission" and result.get("status") == "no_submission":
        return 0.0
    return None


def state_label(value):
    if isinstance(value, bool):
        return "通过" if value else "失败"
    text = str(value or "").strip().lower()
    if text in PASS:
        return "通过"
    if text in FAIL:
        return "失败"
    return "未知"


def observed_state(entries):
    """Read before/after evidence without assuming one producer spelling."""
    if not isinstance(entries, list):
        return "未知"
    labels = []
    for item in entries:
        if not isinstance(item, dict):
            continue
        value = item.get("state", item.get("observed"))
        labels.append(state_label(value))
    if not labels:
        return "未知"
    if "失败" in labels:
        return "失败"
    if all(x == "通过" for x in labels):
        return "通过"
    return "未知"


def validate_audit(entries, label, errors):
    if not isinstance(entries, list):
        errors.append(f"{label}: must be a list")
        return
    required = ("id", "goal", "target", "region", "state", "observed")
    for index, item in enumerate(entries):
        if not isinstance(item, dict) or any(key not in item for key in required):
            errors.append(f"{label}[{index}]: missing audit fields")


def resolve_parent(root, value):
    raw = Path(str(value))
    candidates = [root.parent / raw, root.parent.parent / raw, Path.cwd() / raw, raw]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate.resolve()
    raise FileNotFoundError(f"parent not found: {value}")


def step_paths(root, result, task, arm, errors):
    raw_steps = result.get("steps")
    if raw_steps is None:
        raw_steps = []
    if not isinstance(raw_steps, list):
        errors.append(f"{arm}/{task}: steps is not a list")
        return []
    paths = []
    for item in raw_steps:
        raw = item.get("path") if isinstance(item, dict) else item
        if not isinstance(raw, str):
            errors.append(f"{arm}/{task}: invalid step path")
            continue
        path = (root / raw).resolve()
        try:
            path.relative_to(root.resolve())
        except ValueError:
            errors.append(f"{arm}/{task}: step escapes root: {raw}")
            continue
        if not path.is_file():
            errors.append(f"{arm}/{task}: missing step: {raw}")
            continue
        try:
            usage(read(path))
        except Exception as exc:  # malformed receipts are alignment failures
            errors.append(f"{arm}/{task}: unreadable step {raw}: {type(exc).__name__}")
            continue
        paths.append(raw.replace("\\", "/"))
    return paths


def grade_path(root, arm, task, parent):
    candidates = [root / arm / "grader" / f"{task}.json", root / "grader" / f"{task}.json"]
    if arm == "PA":
        candidates += [parent / "PA" / "grader" / f"{task}.json", parent / "grader" / f"{task}.json"]
    return next((p for p in candidates if p.is_file()), None)


def load_arm(root, arm, tasks, contracts, parent, errors):
    rows, tokens = {}, Counter()
    for task in tasks:
        folder = (parent / "PA" / task) if arm == "PA" else (root / arm / task)
        result_path = folder / "result.json"
        result = read(result_path) if result_path.is_file() else {}
        if not result_path.is_file():
            errors.append(f"{arm}/{task}: missing result.json")
        if arm != "PA":
            for required in ("status", "files", "steps", "events"):
                if required not in result:
                    errors.append(f"{arm}/{task}: result missing {required}")
        gp = grade_path(root, arm, task, parent)
        grade = read(gp) if gp else {}
        if not gp:
            errors.append(f"{arm}/{task}: missing grader")
        if grade.get("task") not in (None, task):
            errors.append(f"{arm}/{task}: grader task mismatch")
        if result and grade.get("execution") not in (None, result.get("status")):
            errors.append(f"{arm}/{task}: grader/result execution mismatch")
        files = result.get("files") or {}
        if not isinstance(files, dict):
            errors.append(f"{arm}/{task}: files is not an object")
            files = {}
        delivery = folder / "delivery"
        for name, expected in files.items():
            actual = delivery / str(name)
            if not actual.is_file() or (expected and digest(actual) != expected):
                errors.append(f"{arm}/{task}: delivery hash mismatch: {name}")
        steps = step_paths(root if arm != "PA" else parent, result, task, arm, errors)
        for raw in steps:
            path = (root if arm != "PA" else parent) / raw
            add(tokens, usage(read(path)))
        audit_path = root / "audit" / f"{task}.json"
        after_path = folder / "after.json"
        audit = read(audit_path) if audit_path.is_file() else []
        after = read(after_path) if after_path.is_file() else []
        if not audit_path.is_file():
            errors.append(f"{arm}/{task}: missing audit/{task}.json")
        if arm != "PA" and not after_path.is_file():
            errors.append(f"{arm}/{task}: missing after.json")
        validate_audit(audit, f"audit/{task}", errors)
        if arm != "PA":
            validate_audit(after, f"{arm}/{task}/after.json", errors)
        rows[task] = {
            "score": score(grade, result),
            "dim1": (grade.get("official") or {}).get("dim1_pass"),
            "status": result.get("status", "unknown"),
            "before": observed_state(audit),
            "after": observed_state(after) if arm != "PA" else observed_state(audit),
            "gate": result.get("gate"),
            "reused": bool(result.get("reused")),
            "budget": result.get("budget", result.get("call_budget")),
            "steps": steps,
            "events": result.get("events") or [],
            "files": files,
            "valid": bool(result.get("valid", False)),
            "complete": bool(result.get("complete", False)),
        }
        if arm != "PA":
            validate_events(rows[task]["events"], arm, task, errors)
    return rows, tokens


def event_stats(events):
    accepted = 0
    total = 0
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        total += 1
        accepted += int(event.get("accepted") is True)
    return accepted, total


def validate_events(events, arm, task, errors):
    if not isinstance(events, list):
        errors.append(f"{arm}/{task}: events is not a list")
        return
    for index, event in enumerate(events):
        if not isinstance(event, dict) or not isinstance(event.get("ids"), list) or not isinstance(event.get("accepted"), bool):
            errors.append(f"{arm}/{task}: event {index} must contain ids:list and accepted:bool")
        if isinstance(event, dict) and "responses" in event and not isinstance(event["responses"], list):
            errors.append(f"{arm}/{task}: event {index} responses is not a list")


def pair(rows, left, right, tasks):
    deltas = [rows[right][t]["score"] - rows[left][t]["score"] for t in tasks
              if rows[right][t]["score"] is not None and rows[left][t]["score"] is not None]
    return len(deltas), sum(deltas) / len(deltas) if deltas else None, (
        sum(x > 0 for x in deltas), sum(x == 0 for x in deltas), sum(x < 0 for x in deltas))


def main(root, output):
    root = root.resolve()
    manifest = read(root / "manifest.json")
    tasks = list(manifest["tasks"])
    contracts = manifest.get("contracts", {})
    metadata = {item["id"]: item for item in manifest.get("metadata", []) if isinstance(item, dict) and "id" in item}
    parent = resolve_parent(root, manifest["parent"])
    parent_manifest = read(parent / "manifest.json")
    if tasks != parent_manifest.get("tasks"):
        raise AssertionError("root and parent task lists differ")
    errors = []
    rows = {}
    totals = {}
    for arm in ARMS:
        rows[arm], totals[arm] = load_arm(root, arm, tasks, contracts, parent, errors)
    if errors:
        raise AssertionError("\n".join(errors))

    def fmt(x):
        return "NA" if x is None else f"{x:.2f}"

    fields = ["题", "初审 已过/缺项/未知", "修复包", "PA", "B", "S", "D",
              "B 修好/退化", "S 修好/退化", "D 修好/退化", "D 执行"]
    data, transfers = [], {a: Counter() for a in NEW_ARMS}
    for task in tasks:
        idx = lambda seq: {r["id"]: r["state"] for r in seq}
        init = idx(read(root/"audit"/(task+".json")))
        states = Counter(init.values())
        change = []
        for a in NEW_ARMS:
            new = idx(read(root/a/task/"after.json"))
            if set(init) != set(new):
                raise ValueError(f"unstable audit ids: {a}/{task}")
            fixed = sum(x == "fail" and new[i] == "pass" for i,x in init.items())
            lost = sum(x == "pass" and new[i] != "pass" for i,x in init.items())
            transfers[a].update(fixed=fixed, lost=lost)
            change.append(f"{fixed}/{lost}")
        n = len(manifest["groups"][task])
        data.append([task[-3:], "/".join(str(states[s]) for s in ("pass","fail","unknown")), n,
                     *[fmt(rows[a][task]["score"]) for a in ARMS], *change,
                     "独立委派" if not rows["D"][task]["reused"] else "复用单主控"])
    with output.with_suffix(".csv").open("x", newline="", encoding="utf-8-sig") as stream:
        w = csv.writer(stream)
        w.writerow(fields)
        w.writerows(data)

    lines = ["# OfficeVal：按可验收要求补缺，20 题配对记录", "",
             "PA 为冻结的原始交件。B 为按相同包数常规修订的原作者；S 为按要求验收的原作者；D 仅在多个独立区域需要修复时换成独立作者。四路逐题外部分均为官方归一化分 ×100。", "",
             "各题的“修好/退化”对比最终文件与同一初稿，按要求 ID 计数，不以题数代替。修好指 fail→pass；退化包括 pass→unknown。缺交件时只把结构项判为失败。", "",
             "|"+"|".join(fields)+"|","|"+"|".join("---" for _ in fields)+"|"]
    lines += ["|"+"|".join(map(str,row))+"|" for row in data]
    lines += ["", "## 配对差", "", "|比较|配对数|平均差 /100|胜/平/负|","|---|---:|---:|---|"]
    delegated = [t for t in tasks if not rows["D"][t]["reused"]]
    for left,right,subset,note in (("PA","B",tasks,""),("B","S",tasks,""),("S","D",tasks,""),("S","D",delegated,"（只算真实委派）")):
        n,delta,counts = pair(rows,left,right,subset)
        lines.append(f"|{right}−{left}{note}|{n}|{fmt(delta)}|{'/'.join(map(str,counts))}|")
    lines += ["", "## 价值及用量", "",
              "|路线|均分|人工工时加权|任务价格加权|官方可用性|文件齐全|修好/退化|采用包/实际包|新增调用|策略调用|新增估价（元）|策略估价（元）|",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in ARMS:
        scored = [t for t in tasks if rows[a][t]["score"] is not None]
        def weighted(field):
            ws = {t:float(metadata[t][field]) if field else 1 for t in scored}
            return sum(rows[a][t]["score"]*w for t,w in ws.items())/sum(ws.values()) if sum(ws.values()) else None
        steps = [step for t in tasks for step in rows[a][t]["steps"]]
        active = [t for t in tasks if a != "PA" and not rows[a][t]["reused"]]
        new_steps = [step for t in active for step in rows[a][t]["steps"]]
        new_toks = Counter()
        for step in new_steps:
            add(new_toks, usage(read(root/step)))
        taken, attempted = event_stats([e for t in active for e in rows[a][t]["events"]])
        ok = sum(rows[a][t]["dim1"] is True for t in tasks)
        complete = sum(rows[a][t]["complete"] for t in tasks)
        fix = transfers.get(a,{})
        lines.append(f"|{a}|{fmt(weighted(None))}|{fmt(weighted('human_labor_time'))}|{fmt(weighted('task_price_proxy'))}|{ok}/20|{complete}/20|"
                     f"{fix.get('fixed',0)}/{fix.get('lost',0)}|{taken}/{attempted}|{len(new_steps)}|{len(steps)}|{price(new_toks):.4f}|{price(totals[a]):.4f}|")
    lines += ["", "D 的新增调用仅算真正委派的两题；策略调用包含其余 18 题沿用 S 的工作。PA 的策略费用来自历史轨迹，不是本轮新增。新增估价按项目既有缓存命中/未命中/输出口径，不是账单。工时、价格加权不是实测节约的分钟或金额。", "",
              "B/S/D 的所有交件、署名步骤、费用和评分记录见 [本轮输出](../../outputs/officeval-rg20-20261124)。未改变的文件按整份交付 SHA-256 复用同题官方评分。",
              "另见[仅更换验收门的重放](DEMO2-OFFICEVAL-RG20-GATE-REPLAY-20261124.md)及[拒绝候选的事后评分](DEMO2-OFFICEVAL-RG20-REJECTIONS-20261124.md)。"]
    with output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.root, args.output)
