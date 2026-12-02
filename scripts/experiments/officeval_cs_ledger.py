"""Publish the paired chart checks from frozen receipts; no model or grading calls."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIRST = ROOT / "outputs/officeval-cs01-20261124"
TYPED = ROOT / "outputs/officeval-cs02r-20261124"
OUT = ROOT / "docs/evidence/DEMO2-OFFICEVAL-CS-REQUIREMENT-LEDGER-20261124.md"


def keyed(path):
    records = json.loads(path.read_text(encoding="utf-8"))
    result = {r["id"]: r for r in records}
    if len(result) != len(records):
        raise ValueError(f"duplicate requirement in {path}")
    return result


def main():
    lines = ["# 图表逐项对账：原件、两次配对修复和已知绑定对照", "",
             "同一行是同题同一指标及图型。missing=无图；wrong=图或数据错误；correct=局部通过；unknown=证据不足。"
             "source_region 是问卷的独立保护检查，不计入 47 项图表要求。T 使用事后已知绑定，不是模型。"]
    for num in ("089", "097", "099"):
        task = "officeval_" + num
        seed = keyed(FIRST / "initial" / (task + ".json"))
        copies = [keyed(root / arm / task / "after.json")
                  for root, arm in [(FIRST, "C"), (FIRST, "D"), (FIRST, "T"), (TYPED, "C"), (TYPED, "D")]]
        if any(group.keys() != seed.keys() for group in copies):
            raise ValueError(f"{task}: inconsistent check IDs")
        lines += ["", f"## {num}", "", "|要求|指标 / 图型|核对原件源区|初稿|CS-01 C|CS-01 D|已知绑定 T|CS-02 C|CS-02 D|",
                  "|---|---|---|---|---|---|---|---|---|"]
        counts = Counter()
        for key, initial in seed.items():
            states = [g[key]["state"] for g in copies]
            if key != "source_region" and initial["state"] in {"missing", "wrong"}:
                counts.update(i for i, state in enumerate(states) if state == "correct")
            sources = "；".join(initial["source_refs"])
            desc = f'{initial["metric"]} / {initial["chart_kind"]}'
            lines.append("|" + "|".join([key, desc, sources, initial["state"], *states]) + "|")
        lines += ["", "各路线新修好项数（同表列序）：" + " / ".join(str(counts[i]) for i in range(5)) + "。"]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
