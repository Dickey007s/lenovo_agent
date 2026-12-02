"""Post-hoc, no-model progress-gate diagnostic. See the separately frozen protocol."""

from fractions import Fraction
from pathlib import Path
import re
import shutil
import subprocess
import sys

from officeval_rg_gate_replay import ROOT, SCORER, UPSTREAM, grader, rg

PROTOCOL = Path("docs/evidence/DEMO2-OFFICEVAL-RG20-PROGRESS-PROTOCOL-20261124.md")
REPORT = Path("docs/evidence/DEMO2-OFFICEVAL-RG20-PROGRESS-REPLAY-20261124.md")


def metric(k, audit, unit, folder):
    if k.endswith("090"):
        values = []
        for field in ("weights","volume"):
            row, = [r for r in audit if r["id"].endswith("."+field)]
            m = re.match(r"(\d+)/(\d+) numeric matches",row["observed"])
            if not m:
                return None
            values.append([int(x) for x in m.groups()])
        return {"numeric_matches":values}
    from officeval_rg_slides import _deck, _toc, _text
    specs = [v.split("、") for v in re.findall(r"^[^：:\n]+[：:]([^\n]+、[^\n]+)$",unit["goal"],re.M)]
    deck = _deck(folder/unit["name"])
    page = _toc(deck)
    if page is None or len(specs)!=4:
        return None
    shapes=list(deck.slides[page].shapes)
    counts,ratios=[],[]
    for i,names in enumerate(specs,1):
        row, = [r for r in audit if r["id"].endswith(".group-"+str(i))]
        box = re.search(r"box=(\d+),(\d+),(\d+),(\d+)",row["observed"])
        if not box or len(names)!=3:
            return None
        l,t,r,b=map(int,box.groups())
        group=[]
        for n in names:
            counts.append(sum(_text(s).count(n) for s in shapes))
            matches=[]
            for s in shapes:
                if _text(s)!=n:
                    continue
                w,h=int(s.width),int(s.height)
                if not w or not h:
                    matches.append(Fraction(0))
                else:
                    x=max(0,min(r,s.left+w)-max(l,s.left))
                    y=max(0,min(b,s.top+h)-max(t,s.top))
                    matches.append(Fraction(x*y,w*h))
            group.append(max(matches,default=Fraction(0)))
        ratios.append(str(sum(group)/3))
    return {"occurrences":counts,"coverage":ratios}


def decision(k, group, before, after, saved, previous, proposed):
    strict,fixed,regress=rg.reject_or_accept(group,before,after,saved,True)
    if not k.endswith(("058","090")):
        return strict,["S rule"],fixed,regress
    errors=[]
    if not saved: errors.append("no changed approved file")
    if regress: errors.append("previous pass lost")
    if previous is None or proposed is None:
        return False,errors+["metric unavailable"],fixed,regress
    deltas=[]
    if k.endswith("058"):
        for i,(old,new) in enumerate(zip(previous["occurrences"],proposed["occurrences"])):
            if (old>0 and new==0) or max(0,new-1)>max(0,old-1):
                errors.append(f"new missing/duplicate at label {i+1}")
            deltas.append(abs(old-1)-abs(new-1))
        deltas.extend(Fraction(y)-Fraction(x) for x,y in zip(previous["coverage"],proposed["coverage"]))
    else:
        for (x,n),(y,m) in zip(previous["numeric_matches"],proposed["numeric_matches"]):
            if n!=m: errors.append("changed denominator")
            deltas.append(y-x)
    if any(d<0 for d in deltas): errors.append("metric regression")
    if not any(d>0 for d in deltas): errors.append("no strict progress")
    return not errors, errors or ["strict Pareto improvement"],fixed,regress


def replay(m,k):
    from officeval_rg_audit import audit
    task=ROOT/"P"/k
    trace=ROOT/"traces"/k/"P"
    units=m["contracts"][k]["units"]
    current=Path(m["parent"])/"PA"/k/"delivery"
    assert rg.fingerprint(current)==rg.read(current.parent/"result.json")["files"]
    before=rg.read(ROOT/"audit"/(k+".json"))
    rows={r["id"]:r for r in before}
    result=rg.read(ROOT/"B"/k/"result.json")
    groups=m["groups"][k]
    assert not result["errors"] and len(groups)==len(result["steps"])==len(result["events"])
    events,steps=[],[]
    for i,(ids,step,e) in enumerate(zip(groups,result["steps"],result["events"]),1):
        assert ids==e["ids"]
        group=[rows[id_] for id_ in ids]
        hashes=rg.fingerprint(current)
        reuse=e["before"]==hashes
        if reuse:
            candidate=(ROOT/step).parent/f"candidate-{i}"
            assert rg.fingerprint(candidate)==e["candidate"]
            receipt=e["receipt"]
        else:
            candidate=trace/f"candidate-{i}"
            candidate.mkdir(parents=True)
            job=trace/f"request-{i}.json"
            rg.write(job,dict(k=k,units=[u for u in units if u["name"] in {r["target"] for r in group}],
                              current=current.as_posix(),candidate=candidate.as_posix(),
                              code=rg.read(ROOT/step)["code"],image=m["image"]))
            receipt=rg.exec_edit(job)
        after=audit(k,rg.DATA/"task_files"/k,candidate,units)
        prev,prop=(metric(k,before,units[0],current),metric(k,after,units[0],candidate)) if k.endswith(("058","090")) else (None,None)
        keep,reasons,fixed,regressed=decision(k,group,before,after,receipt["saved"],prev,prop)
        entry=dict(ids=ids,original_step=step,original_sha256=rg.digest(ROOT/step),
                   before=hashes,candidate=rg.fingerprint(candidate),source=current.as_posix(),
                   candidate_path=candidate.as_posix(),reused_B_candidate=reuse,accepted=keep,
                   reasons=reasons,metric_before=prev,metric_after=prop,fixed=fixed,regressed=regressed,receipt=receipt)
        path=trace/f"step-{i}.json"
        rg.write(path,entry)
        rg.write(trace/f"audit-{i}.json",dict(before=before,after=after))
        steps.append(path.relative_to(ROOT).as_posix())
        events.append(entry)
        if keep: current,before=candidate,after
    shutil.copytree(current,task/"delivery")
    files=rg.fingerprint(task/"delivery")
    rg.write(task/"after.json",before)
    rg.write(task/"result.json",dict(status="submitted" if files else "no_submission",files=files,steps=steps,
             events=events,errors=[],valid=bool(files),complete=len(files)==len(units)))


def grade(m):
    for k in m["tasks"]:
        arm=ROOT/"P"/k
        result=rg.read(arm/"result.json")
        for name,path in (("PA",Path(m["parent"])/"PA"),("B",ROOT/"B"),("G",ROOT/"G")):
            other=rg.read(path/k/"result.json")
            if other["status"]==result["status"] and rg.fingerprint(path/k/"delivery")==rg.fingerprint(arm/"delivery"):
                val=grader.reused_grade(grader.load_grade(path/"grader"/(k+".json")),k,result["status"],"P",
                                        "byte-identical-to-"+name,result["files"])
                break
        else:
            val=grader.grade_new(k,result,arm,UPSTREAM)
        rg.write(ROOT/"P/grader"/(k+".json"),val)
    n=len(m["tasks"])
    rg.write(ROOT/"P/grader/progress.json",dict(expected=n,executed=n,arm="P",
             scored=sum(grader.load_grade(ROOT/"P/grader"/(k+".json"))["normalized"] is not None for k in m["tasks"])))


def report(m):
    vals={k:{a:grader.load_grade(ROOT/a/"grader"/(k+".json"))["normalized"] for a in "BGP"} for k in m["tasks"]}
    assert len(vals)==20 and all(v is not None for scores in vals.values() for v in scores.values())
    lines=["# RG20-P：部分进展门事后诊断","",
           "这是观察 B/G/S 后冻结规则的开发集重放，不是新的主方法验证。P 只用 B 既有 13 个提案，不重新采样，不按官方分选候选。"
           "规则见 [独立协议](DEMO2-OFFICEVAL-RG20-PROGRESS-PROTOCOL-20261124.md)。",""]
    steps={k:rg.read(ROOT/"P"/k/"result.json")["events"] for k in vals}
    flat=[e for events in steps.values() for e in events]
    assert len(flat)==13
    lines+= [f"20/20 题完成评分；{sum(bool(x) for x in steps.values())} 题有提案；"
             f"13 步中采用 {sum(e['accepted'] for e in flat)}，实际 Docker 重放 {sum(not e['reused_B_candidate'] for e in flat)}，其余复用哈希匹配的 B 候选。",
             "全板均值："+"；".join(f"{a} {sum(v[a] for v in vals.values())/20:.4f}" for a in "BGP")+"。"]
    for a in "GB":
        ds=[v["P"]-v[a] for v in vals.values()]
        lines += [f"- P−{a}：{sum(ds)/20:+.4f}；改善 {sum(d>1e-12 for d in ds)}、下降 {sum(d< -1e-12 for d in ds)}、持平 {sum(abs(d)<=1e-12 for d in ds)}。"]
    lines+= ["","| 题 | 提案/采用 | B | G | P |","|---|---:|---:|---:|---:|"]
    for k,v in vals.items():
        ev=steps[k]
        lines+= [f"| {k[-3:]} | {len(ev)}/{sum(e['accepted'] for e in ev)} | "+" | ".join(f"{v[a]:.4f}" for a in "BGP")+" |"]
    lines+= ["","## 两道改门题",""]
    for k in ("officeval_058","officeval_090"):
        for i,e in enumerate(steps[k],1):
            summary=lambda x: str(x["numeric_matches"]) if k.endswith("090") else (str(x["occurrences"])+"；行框占比 "+str([round(float(Fraction(v)),3) for v in x["coverage"]]))
            lines += [f"- {k[-3:]} 第 {i} 步：{summary(e['metric_before'])} → {summary(e['metric_after'])}；"
                      f"{'采用' if e['accepted'] else '拒绝'}（{'; '.join(e['reasons'])}）。"]
    lines+= ["","全部步前/候选字节哈希、前后逐项审计、精确分数及执行回执保留在 "
             "`outputs/officeval-rg20-20261124/traces/<task>/P/`，交付与官方评分在同运行目录下的 `P/`。"
             "少量手工可量化的目标不能代表完整任务要求，且规则在同一开发集上构造。",""]
    with REPORT.open("x",encoding="utf8") as f: f.write("\n".join(lines))


if __name__=="__main__":
    manifest=rg.read(ROOT/"manifest.json")
    if sys.argv[1:]==["--grade"]:
        grade(manifest)
    else:
        assert len(set(manifest["tasks"]))==20 and sum(map(len,manifest["groups"].values()))==13
        for name in ("officeval_rg20.py","officeval_rg_audit.py","officeval_rg_slides.py","officeval_rg_mutate.py","officeval_rg_office.py"):
            assert rg.digest(rg.HERE/name)==manifest["methods"][name]
        rg.write(ROOT/"P/manifest.json",dict(**manifest,arm="P",model_calls=0,proposal_source="B",
                 post_hoc=True,protocol_sha256=rg.digest(PROTOCOL),method_sha256=rg.digest(Path(__file__))))
        for k in manifest["tasks"]: replay(manifest,k)
        subprocess.run([str(SCORER),__file__,"--grade"],check=True)
        report(manifest)
