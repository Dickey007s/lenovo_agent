"""Independent, offline readback of OfficeVal chart experiment deliveries and grades."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import quote
import os

from officeval_cs_run import audit


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inventory(path):
    if not path.is_dir():
        raise ValueError(f"missing delivery directory: {path}")
    return {p.relative_to(path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(path.rglob("*")) if p.is_file()}


def check_arm(parent, route, task, active, baseline, regrade, receipt_dir):
    folder = route / task
    result, grade = load(folder / "result.json"), load(route / "grader" / (task + ".json"))
    files = inventory(folder / "delivery")
    if regrade:
        from officeval_cs_record import UPSTREAM
        from officeval_rg_grade import grade_new
        fresh = grade_new(task, result, folder, UPSTREAM)
        if (fresh["normalized"] != grade["normalized"] or fresh.get("official", {}).get("status") != "ok"
                or fresh.get("execution") != grade["execution"] or grade.get("task") != task):
            raise ValueError(f"independent regrade disagrees: {folder}")
        fresh["artifact_sha256"] = files
        receipt_dir.mkdir(parents=True, exist_ok=True)
        with (receipt_dir / (task + ".json")).open("x", encoding="utf-8") as out:
            json.dump(fresh, out, ensure_ascii=False, indent=2)
        grade = fresh
    binding = grade.get("cs04_binding", grade.get("cs_binding", {}))
    grade_hash = binding.get("artifact_sha256", grade.get("artifact_sha256"))
    if files != result["files"] or files != grade_hash or grade["task"] != task:
        raise ValueError(f"grade not bound to exact delivery: {folder}")
    if grade["execution"] != result["status"] or bool(files) != (result["status"] == "submitted"):
        raise ValueError(f"inconsistent submission status {folder}")
    score = grade["normalized"]
    if score is not None and (type(score) not in (float, int) or not 0 <= score <= 1):
        raise ValueError(f"invalid numeric score: {folder}")
    if not active:
        if files != baseline["seed_files"][task]:
            raise ValueError(f"unexpected mutation outside subset: {folder}")
        return score, None
    seed = load(parent / "initial" / (task + ".json"))
    after = {r["id"]: r for r in audit(task, folder / "delivery")}
    if set(after) != {r["id"] for r in seed}:
        raise ValueError(f"requirement identity drift: {task}")
    if any(row["state"] == "correct" and after[row["id"]]["state"] != "correct" for row in seed):
        raise ValueError(f"lost seed requirement: {folder}")
    if task.endswith("089") and not all(r["protected"] for r in after.values()):
        raise ValueError(f"modified financial source: {folder}")
    fixed = [r["id"] for r in seed if r["id"] != "source_region"
             and r["state"] in ("missing", "wrong") and after[r["id"]]["state"] == "correct"]
    return score, len(fixed)


def summarize(scores, ids, weights):
    valid = [k for k in ids if scores[k] is not None]
    values = []
    for style in (None, "human_labor_time", "task_price_proxy"):
        w = {k: (float(weights[k][style]) if style else 1.) for k in valid}
        if not w or not all(math.isfinite(v) and v > 0 for v in w.values()):
            raise ValueError(f"invalid weights: {style}")
        values.append(100 * sum(w[k] * scores[k] for k in valid) / sum(w.values()))
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=Path("outputs/officeval-cs02r-20261124"))
    parser.add_argument("--route", action="append", required=True, help="label=path containing task directories and grader/")
    parser.add_argument("--active-only", action="append", default=[], help="route only ran 3 tasks; other 17 explicitly inherit reference D")
    parser.add_argument("--regrade", action="append", default=[], help="independently grade the three touched artifacts for this route")
    parser.add_argument("--receipts", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    m = load(args.reference / "manifest.json")
    weight = {t["id"]: t for t in m["metadata"]}
    tasks, active = m["tasks"], m["active_tasks"]
    if len(set(tasks)) != 20 or len(set(active)) != 3:
        raise ValueError("unexpected reference manifest")
    if args.regrade and args.receipts is None:
        parser.error("--regrade requires --receipts")
    table, detail, missing, scorecards, labels = [], [], None, {}, []
    for option in args.route:
        label, path = option.split("=", 1)
        labels.append(label)
        data = {}
        for k in tasks:
            inherited = label in args.active_only and k not in active
            route = args.reference / "D" if inherited else Path(path)
            regrade = label in args.regrade and k in active
            out = args.receipts / label if regrade else None
            score, count = check_arm(args.reference, route, k, k in active, m, regrade, out)
            receipt = (out if regrade else route / "grader") / (k + ".json")
            href = quote(Path(os.path.relpath(receipt, args.out.parent)).as_posix(), safe="/._-")
            val = "NA" if score is None else f"{100*score:.2f}"
            scorecards[k, label] = f"[{val}]({href})" + ("¹" if inherited else "")
            data[k] = (score, count)
        scores = {k: s for k, (s, _) in data.items()}
        seen = {k for k in tasks if scores[k] is None}
        if missing is not None and missing != seen:
            raise ValueError("different effective denominators; make separate tables")
        missing = seen
        total = sum(data[k][1] for k in active)
        for ids, name in ((tasks, "全板"), (active, "触发")):
            means = summarize(scores, ids, weight)
            table.append(f"|{label}|{name}|{len(set(ids)-seen)}/{len(ids)}|{total}/45|" +
                         "|".join(f"{v:.2f}" for v in means) + "|")
        for k in active:
            s, fixed = data[k]
            detail.append(f"|{label}|{k[-3:]}|{weight[k]['human_labor_time']}|{weight[k]['task_price_proxy']}|{fixed}|"
                          + (f"{100*s:.2f}|" if s is not None else "NA|"))
    lines = ["# CS-03 / CS-04 最终文件独立复核", "",
             "直接读取各路线最终交件，重新计算文件名与 SHA-256，并与评分回执、提交状态核对。"
             "对三道触发题重新运行冻结的图表对账器，而非累加执行日志中的成功次数。"
             "其余 17 题逐件与共同初稿比对。这里没有重新调用模型，也不是第二套独立的图表判据。", "",
             "|路线|题集|有分 / 总题|触发三题新修|等权分|工时加权分|价格加权分|",
             "|---|---|---:|---:|---:|---:|---:|", *table, "",
             "缺分：" + "、".join(sorted(missing)) + "。加权仅改变任务重要性，不代表实际节省。", "",
             "|路线|触发题|原标注工时（分钟）|原标注价格代理|新修对|官方分|",
             "|---|---|---:|---:|---:|---:|", *detail, "", "## 各题分数与评分回执", "",
             "¹ 未运行该路线，按协议沿用 CS-02r 同一题的未改初稿，经文件哈希核对。", "",
             "|题号|" + "|".join(labels) + "|", "|---|" + "---:|" * len(labels),
             *["|" + k[-3:] + "|" + "|".join(scorecards[k, l] for l in labels) + "|" for k in tasks]]
    with args.out.open("x", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
