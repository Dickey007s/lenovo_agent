"""Post-hoc official scoring of rejected CS-01 candidates. Never calls a model."""

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from officeval_cs_record import UPSTREAM, checked, fmt, link, verified
from officeval_rg_grade import grade_new, parent_dir, read, sha256


def dump(path, value):
    with path.open("x", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write("\n")


def main(root, output):
    root, output = root.resolve(), output.resolve()
    ledger = root / "rejected-official-v1.json"
    if output.exists() or ledger.exists():
        raise FileExistsError("use a new immutable output")
    manifest = read(root / "manifest.json")
    parent = parent_dir(root, manifest["parent"])
    cache, rows = {}, []
    for task in manifest["active_tasks"]:
        arm = manifest["seed_arms"][task]
        _, seed = verified(parent / arm / task)
        original = read(parent / arm / "grader" / (task + ".json"))
        base = checked(original, task, "submitted")
        key = lambda hashes: (task, tuple(sorted(hashes.items())))
        cache[key(seed)] = original
        for lane in ("C", "D"):
            directory = root / "traces" / task / lane
            for event_path in sorted(directory.glob("event-*.json")):
                step = event_path.stem.split("-")[-1]
                event = read(event_path)
                candidate = directory / ("candidate-" + step)
                files = list(candidate.iterdir())
                if any(not p.is_file() or p.is_symlink() for p in files):
                    raise ValueError(candidate)
                hashes = {p.name: sha256(p) for p in files}
                if event["accepted"] or event["source"] != seed or hashes != event["candidate"]:
                    raise ValueError(f"source not frozen seed or candidate mismatch: {event_path}")
                reuse = key(hashes) in cache
                if not reuse:
                    with TemporaryDirectory() as tmp:
                        work = Path(tmp)
                        shutil.copytree(candidate, work / "delivery")
                        if {p.name: sha256(p) for p in (work / "delivery").iterdir()} != hashes:
                            raise ValueError("temporary delivery copy mismatch")
                        cache[key(hashes)] = grade_new(task, {"files": hashes, "status": "submitted"}, work, UPSTREAM)
                grade = cache[key(hashes)]
                score = checked(grade, task, "submitted")
                prop = read(directory / ("proposal-" + step + ".json"))
                receipt = json.loads(event["receipt"]["output"])["receipts"]
                rows.append(dict(task=task, arm=lane, step=step, source=base, score=score,
                                 delta=None if base is None or score is None else score-base,
                                 event=str(event_path.relative_to(root)), source_hashes=seed,
                                 candidate_hashes=hashes, changed=hashes != seed, reused=reuse,
                                 model_returned=bool(prop.get("code")), model_usage=bool(prop.get("usage")),
                                 execution=receipt, rc=event["receipt"]["rc"], scope=event["scope"],
                                 newly_correct=event["newly_correct"], regressed=event["regressed"],
                                 outside_scope=event["outside_scope"], owned=event["owned"],
                                 protected=event["protected"], grade=grade))
    if len(rows) != 26:
        raise ValueError(f"expected 26 recorded attempts, got {len(rows)}")
    def statuses(r):
        return ",".join(x["status"] for x in r["execution"])
    changed = [r for r in rows if r["changed"]]
    scored = [r for r in changed if r["delta"] is not None]
    wins = sum(r["delta"] > 1e-10 for r in scored)
    losses = sum(r["delta"] < -1e-10 for r in scored)
    lines = ["# CS-01：被拒候选的独立官方复评", "",
             f"26 个包均未发布。{len(changed)} 个改变文件字节；其中 {len(scored)} 个有成对官方分。"
             f"候选相对当时源件 {wins} 升、{len(scored)-wins-losses} 平、{losses} 降，"
             f"{len(changed)-len(scored)} 个 NA。这里只解释拒收的代价，不按事后分数选择新政策。", "",
             "逐包核对源文件清单等于父实验同题 seed 的完整 SHA-256 清单，逐一重算候选文件名及 SHA-256。"
             "只在同题同提交状态且整份交件相同时复用；不同字节交给 Windows 官方逐题评分器，"
             "不重跑提案，不修改主实验的发布与评分。分数为归一化值乘 100。", "",
             "|路线（分母为包）|模型返回提案/有用量|修改回执 saved/unchanged/failed|字节变化|通过范围门|至少一项目标新修好|",
             "|---|---|---|---:|---:|---:|"]
    for arm in ("C", "D"):
        group = [r for r in rows if r["arm"] == arm]
        stats = Counter(statuses(r) for r in group)
        lines.append(f"|{arm}（{len(group)}）|{sum(r['model_returned'] for r in group)}/{sum(r['model_usage'] for r in group)}|"
                     f"{stats['saved']}/{stats['unchanged']}/{stats['failed']}|{sum(r['changed'] for r in group)}|"
                     f"{sum(r['scope']['ok'] for r in group)}|{sum(bool(r['newly_correct']) for r in group)}|")
    failed = Counter(x["error"].split(":", 1)[0] for r in rows for x in r["execution"] if x["status"] == "failed")
    lines += ["", "模型回执、修改代码执行、字节变化、局部规则认定修好，以及官方得分是不同证据。"
              "以下为修改程序写出的异常类型（不是模型服务失败）：" +
              "；".join(f"{name} {n} 次" for name, n in failed.most_common()) + "。", "",
              "|题－路线－步（原始事件）|代码回执|字节改变|范围门|新增修好数|源分|候选分|差|评分来源|",
              "|---|---|---|---|---:|---:|---:|---:|---|"]
    for r in rows:
        label = f"{r['task'][-3:]}-{r['arm']}-{r['step']}"
        scope = "通过" if r["scope"]["ok"] else "; ".join(r["scope"]["reasons"])
        cells = [link(root / r["event"], output, label), statuses(r), "是" if r["changed"] else "否", scope,
                 str(len(r["newly_correct"])), fmt(r["source"]), fmt(r["score"]), fmt(r["delta"]),
                 "同题同字节" if r["reused"] else "独立评分"]
        lines.append("|" + "|".join(cells) + "|")
    lines += ["", "基于冻结规则，新增修好只计从不正确变为正确的受管目标，不是对所有可能进展的语义判决。"
              "范围门的原因与是否产生新增正确目标可重叠，不能相加成独立样本。", "",
              link(ledger, output, "逐包哈希、执行、门控与官方原始评分账本")]
    dump(ledger, rows)
    with output.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.root, args.output)
