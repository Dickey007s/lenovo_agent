"""Gate-only counterfactual: replay existing blind proposals, never request a new one."""

from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

import officeval_rg_grade as grader
import officeval_rg20 as rg


ROOT = Path("outputs/officeval-rg20-20261124")
SCORER = Path("outputs/officeval-full-20261123/scorer-venv/Scripts/python.exe")
UPSTREAM = Path("outputs/officeval-full-20261123/upstream")
REPORT = Path("docs/evidence/DEMO2-OFFICEVAL-RG20-GATE-REPLAY-20261124.md")


def replay(root, k, manifest, audit):
    arm, trace = root/"G"/k, root/"traces"/k/"G"
    base = Path(manifest["parent"])/"PA"/k
    blind = root/"B"/k
    before = rg.read(root/"audit"/(k+".json"))
    current = base/"delivery"
    seed = rg.fingerprint(current)
    assert seed == rg.read(base/"result.json")["files"]
    byid = {r["id"]:r for r in before}
    result = rg.read(blind/"result.json")
    slots = manifest["groups"][k]
    assert not result["errors"] and len(result["steps"]) == len(result["events"]) == len(slots)
    steps, events = [], []
    units = manifest["contracts"][k]["units"]
    for i, (ids, step, old) in enumerate(zip(slots,result["steps"],result["events"]),1):
        group = [byid[id_] for id_ in ids]
        assert old["ids"] == ids
        code = rg.read(root/step)["code"]
        candidate = (root/step).parent/f"candidate-{i}"
        hashes = rg.fingerprint(current)
        reuse = hashes == old["before"]
        if reuse:
            assert rg.fingerprint(candidate) == old["candidate"]
            receipt = old["receipt"]
        else:
            candidate = trace/f"candidate-{i}"
            candidate.mkdir(parents=True)
            targets = {r["target"] for r in group}
            job = trace/f"request-{i}.json"
            rg.write(job,dict(k=k,units=[u for u in units if u["name"] in targets],
                              current=current.as_posix(),candidate=candidate.as_posix(),code=code,image=manifest["image"]))
            receipt = rg.exec_edit(job)
        after = audit(k,rg.DATA/"task_files"/k,candidate,units)
        keep,fixed,regressed = rg.reject_or_accept(group,before,after,receipt["saved"],True)
        event = dict(ids=ids,accepted=keep,fixed=fixed,regressed=regressed,before=hashes,
                     candidate=rg.fingerprint(candidate),receipt=receipt,reused_B_candidate=reuse,
                     original_step=step,step_sha256=rg.digest(root/step),candidate_path=candidate.as_posix())
        path = trace/f"step-{i}.json"
        rg.write(path,event)
        rg.write(trace/f"audit-{i}.json",after)
        events.append(event)
        steps.append(path.relative_to(root).as_posix())
        if keep:
            current,before = candidate,after
    shutil.copytree(current,arm/"delivery")
    files = rg.fingerprint(arm/"delivery")
    rg.write(arm/"after.json",before)
    rg.write(arm/"result.json",dict(status="submitted" if files else "no_submission",files=files,
             valid=bool(files),complete=len(files)==len(units),steps=steps,events=events,errors=[],seed=seed))
    print(k, "G", len(events), "replayed", sum(not e["reused_B_candidate"] for e in events),flush=True)


def grade(root,k,manifest):
    arm = root/"G"/k
    dest = arm.parent/"grader"/(k+".json")
    if dest.exists():
        return
    result = rg.read(arm/"result.json")
    for source,path in (("PA",Path(manifest["parent"])/"PA"),("B",root/"B")):
        other = rg.read(path/k/"result.json")
        if result["status"] == other["status"] and rg.fingerprint(arm/"delivery") == rg.fingerprint(path/k/"delivery"):
            src = path/"grader"/(k+".json")
            while not src.exists():
                time.sleep(3)
            value = grader.reused_grade(grader.load_grade(src),k,result["status"],"G","byte-identical-to-"+source,result["files"])
            break
    else:
        value = grader.grade_new(k,result,arm,UPSTREAM)
    rg.write(dest,value)


def report(root,manifest):
    tasks = manifest["tasks"]
    values, rows = {}, []
    event_count = Counter()
    for k in tasks:
        scores = {a:grader.load_grade(root/a/"grader"/(k+".json"))["normalized"] for a in "BGS"}
        values[k] = scores
        events = rg.read(root/"G"/k/"result.json")["events"]
        event_count["steps"] += len(events)
        event_count["adopted"] += sum(e["accepted"] for e in events)
        event_count["replayed"] += sum(not e["reused_B_candidate"] for e in events)
        event_count["active"] += bool(events)
        def fmt(x):
            return "NA" if x is None else f"{x:.4f}"
        rows.append("| " + " | ".join([k[-3:],str(len(events)),*(fmt(scores[a]) for a in "BGS"),
                    *(fmt(None if None in (scores[a],scores[b]) else scores[a]-scores[b]) for a,b in (("G","B"),("S","G")))])+" |")
    means = []
    for a,b,scope in (("G","B","只换验收门"),("S","G","反馈引导生成新提案")):
        pairs = [v[a]-v[b] for v in values.values() if None not in (v[a],v[b])]
        if not pairs:
            raise ValueError("no scored pairs")
        means.append(f"- {scope}（{a}−{b}）：{len(pairs)}/20 对有有效分数，平均差 {sum(pairs)/len(pairs):+.4f}；"
                     f"上升 {sum(d>1e-12 for d in pairs)}、下降 {sum(d< -1e-12 for d in pairs)}、不变 {sum(abs(d)<=1e-12 for d in pairs)}。")
    totals = []
    for a in "BGS":
        nums = [v[a] for v in values.values() if v[a] is not None]
        totals.append(f"{a} {sum(nums)/len(nums):.4f}（{len(nums)}/20）")
    message = "\n".join([
        "# RG20：只更换验收门的盲提案重放（G）","",
        "G 从同一 PA 草稿出发，按 B 的冻结顺序复用同一段提案代码。采用规则与 S 完全相同。没有重新调用模型。"
        "仅当当前全部文件哈希与 B 步前一致才直接复用 B 候选；否则在当前已采用文件上隔离重放。","",
        f"20 个冻结任务中 {event_count['active']} 个有初始修复组；共 {event_count['steps']} 个盲提案，"
        f"直接复用候选 {event_count['steps']-event_count['replayed']}、实际 Docker 重放 {event_count['replayed']}、"
        f"G 采用 {event_count['adopted']}。无修复组的题也保留在全板分母中。","",
        "官方归一化分数等权均值："+"；".join(totals)+"。",*means,"",
        "G−B 衡量这批固定提案沿两种采用路径的结果差异。S−G 还包含重新采样、不同历史上下文和后续草稿状态，"
        "不是反馈文字本身的纯因果效应。该面板有意选取，不估计泛化收益。","",
        "| 任务 | 盲提案 | B | G | S | G−B | S−G |","|---|---:|---:|---:|---:|---:|---:|",*rows,"",
        "证据目录：`outputs/officeval-rg20-20261124/G/`（manifest、每题交付、after/result、grader），"
        "`traces/<task>/G/`（原始提案引用及哈希、当前及候选哈希、接受决定、必要时的真实重放）。"
        "复用官方分仅限同题、同提交状态、全部文件名和字节哈希完全一致；否则调用同一官方评分器。",""])
    with REPORT.open("x",encoding="utf8") as f:
        f.write(message)
    print(message.splitlines()[6:10],flush=True)


def main():
    root=ROOT
    m=rg.read(root/"manifest.json")
    assert len(set(m["tasks"]))==len(m["tasks"])==20
    if sys.argv[1:]==["--grade"]:
        for k in m["tasks"]:
            grade(root,k,m)
        expected=len(m["tasks"])
        rg.write(root/"G/grader/progress.json",dict(expected=expected,executed=expected,
                 scored=sum(grader.load_grade(root/"G/grader"/(k+".json"))["normalized"] is not None for k in m["tasks"]),arm="G"))
        return
    for name in ("officeval_rg20.py","officeval_rg_audit.py","officeval_rg_mutate.py","officeval_rg_office.py","officeval_rg_slides.py"):
        assert rg.digest(rg.HERE/name)==m["methods"][name]
    from officeval_rg_audit import audit
    rg.write(root/"G/manifest.json",dict(**m,arm="G",replay_method_sha256=rg.digest(Path(__file__)),model_calls=0,
                                          proposal_source="B",adoption_rule="S"))
    pending = set(m["tasks"])
    while pending:
        for k in sorted(pending):
            if grader.result_ready(root/"B"/k/"result.json"):
                replay(root,k,m,audit)
                pending.remove(k)
        if pending:
            time.sleep(3)
    subprocess.run([str(SCORER),__file__,"--grade"],check=True)
    while any(not (root/a/"grader"/(k+".json")).exists() for k in m["tasks"] for a in "BS"):
        time.sleep(3)
    report(root,m)


if __name__=="__main__":
    main()
