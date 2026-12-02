"""Prepare six counterbalanced human review sheets from a completed synthetic split run."""
import argparse
import csv
import json
import random
from pathlib import Path

from .demo2_split_exception import ARMS, CASES, digest


def allocate(cases, seed):
    # Each reviewer sees each source family once and each route once.
    arms = list(ARMS)
    rng = random.Random(seed)
    rng.shuffle(arms)
    slots = list(range(6))
    rng.shuffle(slots)
    for form, slot in enumerate(slots, 1):
        tasks = [(case["id"], (slot // 3 + i) % 2 + 1, arms[(slot + i) % 3])
                 for i, case in enumerate(cases)]
        rng.shuffle(tasks)
        for page, (case, variant, arm) in enumerate(tasks, 1):
            yield form, f"F{form}-{page}", case, variant, arm


def sheet(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(report_path, dest):
    spec = json.loads(CASES.read_bytes())
    data = json.loads(report_path.read_bytes())
    if data["manifest_digest"] != digest(spec):
        raise ValueError("Manifest differs from frozen run")
    cases = {c["id"]: c for c in spec["pairs"]}
    rows = {(r["case"], r["variant"], r["arm"]): r for r in data["rows"]}
    if len(cases) != 3 or len(rows) != len(data["rows"]) or len(rows) != 18:
        raise ValueError("Expected 3 families x 2 variants x 3 routes")
    forms, key = {}, []
    for form, code, scene, variant, arm in allocate(spec["pairs"], digest(data)):
        c = cases[scene]
        refs = {**c["body"], **c["annex"], "S4": c["variants"][variant-1]["line"]}
        cells = rows[scene, variant, arm]["score"]["fields"]
        draft = []
        for field, opts in c["fields"].items():
            x = cells[field]
            value = opts[x["option"]] if x["option"] is not None else "（无可识别选项）"
            draft.append(f"{field}：{value}；引用：{', '.join(x['cited_ids'] or []) or '无可识别来源'}")
        forms.setdefault(form, []).append({
            "题号": code, "待办": c["task"], "原始材料": "\n".join(f"{i}：{refs[i]}" for i in sorted(refs)),
            "待核对交付": "\n".join(draft), "能否直接交付": "", "需修改的字段与改后内容": "",
            "实际补查的来源编号": "", "实际核对秒数": "", "备注": ""})
        key.append(dict(code=code, case=scene, variant=variant, arm=arm))
    dest.mkdir(parents=True, exist_ok=False)
    for form, items in forms.items():
        sheet(dest / f"reviewer-{form}.csv", items)
    sheet(dest / "organizer-only.csv", key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("new_directory", type=Path)
    args = parser.parse_args()
    build(args.report, args.new_directory)
