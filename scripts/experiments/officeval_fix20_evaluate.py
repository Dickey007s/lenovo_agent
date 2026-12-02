"""Freeze every selection before opening any grading receipt; then grade identical bytes once."""
import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path
from statistics import mean
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from officeval_hg_report import actual_artifacts
from officeval_rg_grade import grade_new, read, sha256


REF = Path("outputs/officeval-cs02r-20261124")
BASE = Path("outputs/officeval-cs04-20261125/runs/v3/partial/C")
ROOT = Path("outputs/officeval-fix20-01-20261125")
DECISIONS = ROOT / "policy-decisions.json"
UPSTREAM = Path("outputs/officeval-full-20261123/upstream")
REPORT = Path("docs/evidence/DEMO2-FIX20-01-RESULTS-20261125.md")
PANEL = "facc9b61b65b1de6fcff11ab7f434ff519282a3b4d6d4e9d04f5eb76294f0bfd"


def manifest():
    m = read(REF / "manifest.json")
    if hashlib.sha256(("\n".join(m["tasks"]) + "\n").encode()).hexdigest() != PANEL:
        raise ValueError("fixed panel mismatch")
    return m


def immutable(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as out:
        json.dump(value, out, ensure_ascii=False, indent=2, allow_nan=False)


def snapshots(t):
    items = []
    for path in (BASE/t, ROOT/"tasks"/t):
        info = read(path / "result.json")
        hashes = actual_artifacts(path, info)
        # The SDK may stage the unmodified seed even when it reports no saved mutation.
        if (hashes is None and items and info.get("status") == "no_change"
                and info.get("candidate_available") is False and info.get("changed_files") == []
                and info.get("files") == {} and info.get("seed_files") == items[0][2]
                and actual_artifacts(path, {"files":items[0][2]}) == items[0][2]):
            hashes = {}
        if hashes is None or hashes != info["files"]:
            raise ValueError(f"delivery hash mismatch: {path}")
        items.append((path, info, hashes))
    return items


def select():
    from officeval_fix20_select import choose
    m = manifest()
    decisions = {}
    for t in m["tasks"]:
        (base, _, prior), (candidate, rec, files) = snapshots(t)
        units = m["contracts"][t]["units"]
        if not files.keys() <= {unit["name"] for unit in units}:
            raise ValueError(f"unexpected delivered file: {candidate}")
        instruction = read(Path("outputs/ov-full-data/tasks") / (t+".json"))["instruction"]
        gate = choose(instruction, m["contracts"][t], base/"delivery", candidate/"delivery")
        if not isinstance(gate.get("accepted"), bool):
            raise ValueError(f"invalid selector response: {t}")
        fresh = bool(files and prior != files and rec["status"] == "submitted")
        decisions[t] = {"base": prior, "candidate": files, "fresh": fresh, "status": rec["status"],
                        "P": fresh, "V": fresh and gate["accepted"], "gate": gate}
        if ROUND == "02":
            from officeval_fix20_plus import choose_plus
            w = choose_plus({"id":t,"inputs":m["inputs"][t]}, instruction, m["contracts"][t],
                            base/"delivery", candidate/"delivery", gate)
            if type(w.get("accepted")) != bool:
                raise ValueError("invalid extra check result")
            decisions[t].update(W=fresh and w["accepted"], extra_gate=w)
    paths = [Path(__file__), Path(__file__).with_name("officeval_fix20_select.py"),
             Path("docs/evidence/DEMO2-FIX20-01-SELECTION-PROTOCOL.md"), REF/"manifest.json"]
    if ROUND == "02":
        paths.extend([Path(__file__).with_name("officeval_fix20_plus.py"),
                      Path(__file__).with_name("officeval_cs_survey.py"),
                      Path(__file__).with_name("officeval_cs_audit.py"),
                      Path("docs/evidence/DEMO2-FIX20-02-SELECTOR-PLUS.md")])
    immutable(DECISIONS, {"panel": PANEL, "methods": {p.name:sha256(p) for p in paths}, "items": decisions})


def num(x):
    if x is None:
        return None
    if type(x) not in (int,float) or not math.isfinite(x) or not 0 <= x <= 1:
        raise ValueError("invalid official score")
    return 100*x


def fmt(x):
    return "NA" if x is None else f"{x:.2f}"


def lnk(label, path):
    rel = Path(os.path.relpath(path, REPORT.parent)).as_posix()
    return f"[{label}]({quote(rel,safe='/._-')})"


def grade():
    m = manifest()
    choices = read(DECISIONS)
    decisions = choices["items"]
    if list(decisions) != m["tasks"] or choices["panel"] != PANEL:
        raise ValueError("wrong decision panel")
    rows = {}
    for t, d in decisions.items():
        (base, base_result, old), (path, _, hashes) = snapshots(t)
        if old != d["base"] or hashes != d["candidate"]:
            raise ValueError("bytes changed after decision")
        base_g = BASE/"grader"/(t+".json")
        g = read(base_g)
        bound = g.get("cs04_binding", g.get("cs_binding", {})).get("artifact_sha256", g.get("artifact_sha256"))
        if old != bound or g["task"] != t or g["execution"] != base_result["status"]:
            raise ValueError("baseline receipt inconsistent: " + t)
        val = num(g["normalized"])
        pg, point = base_g, val
        if d["P"]:
            pg = ROOT/"candidate-grader"/(t+".json")
            if not pg.exists():
                response = grade_new(t, {"status":"submitted", "files":hashes}, path, UPSTREAM)
                immutable(pg, {**response, "files": hashes, "frozen_choices":sha256(DECISIONS)})
            resp = read(pg)
            if (resp["files"] != hashes or resp["task"] != t or resp["execution"] != "submitted"
                    or resp["frozen_choices"] != sha256(DECISIONS)):
                raise ValueError("unbound candidate grade")
            point = num(resp["normalized"])
        rows[t] = {"B":val,"P":point,"V":point if d["V"] else val,"B_path":base_g,"P_path":pg,
                   "V_path":pg if d["V"] else base_g}
    good = [t for t,r in rows.items() if all(r[a] is not None for a in "BPV")]
    if not good:
        raise ValueError("no comparable grades")
    lines = [f"# FIX20-{ROUND}：同一 20 题、同一批候选，只换采用规则", "",
             lnk("选择冻结回执（先于本轮评分）",DECISIONS)+" · "+lnk("生成清单",ROOT/"manifest.json")+" · "+lnk("生成协议",REPORT.parent/f"DEMO2-FIX20-{ROUND}-GENERATION-PROTOCOL.md"),
             "", "|路线|自身有分/20|共同有分|等权分|工时加权|价格加权|", "|---|---:|---:|---:|---:|---:|"]
    meta = {r["id"]:r for r in m["metadata"]}
    for a,label in zip("BPV",("B 冻结起点","P 有新件便采用","V 验收后采用")):
        vals = []
        for w in (None,"human_labor_time","task_price_proxy"):
            weights = [meta[t][w] if w else 1 for t in good]
            vals.append(sum(rows[t][a]*wi for t,wi in zip(good,weights))/sum(weights))
        lines.append(f"|{label}|{sum(r[a] is not None for r in rows.values())}/20|{len(good)}|"+"|".join(map(fmt,vals))+"|")
    lines += ["", "|配对|均分差（百分点）|胜 / 平 / 负（题）|","|---|---:|---|"]
    for a,b in (("P","B"),("V","B"),("V","P")):
        ds = [rows[t][a]-rows[t][b] for t in good]
        w,l = sum(x>1e-8 for x in ds),sum(x< -1e-8 for x in ds)
        lines.append(f"|{a} − {b}|{mean(ds):+.2f}|{w} / {len(ds)-w-l} / {l}|")
    oracle = mean(max(rows[t]["B"],rows[t]["P"]) for t in good)
    lost = oracle - mean(rows[t]["V"] for t in good)
    lines += ["",f"事后诊断：假设知道官方分，逐题取已有两件的较高分，均分为 {oracle:.2f}。"
              f"实际 V 距此值 {lost:.2f} 分。这是同一批候选的选择上限，不是可部署策略，也不参与选择。"]
    lines += ["","## 逐题结果","","点击分数可打开对应交件的官方评分回执。未采取新件时，沿用同题同字节的 B 分。未返回候选与官方零分是两回事。","",
              "|固定题号|起点|有不同字节的新件|验收决策|B /100|P /100|V /100|V−B|","|---|---|---|---|---:|---:|---:|---:|"]
    for t in rows:
        d,r = decisions[t],rows[t]
        cells = [lnk(fmt(r[a]),r[a+"_path"]) for a in "BPV"]
        delta = fmt(r["V"]-r["B"]) if r["B"] is not None and r["V"] is not None else "NA"
        lines.append("|"+"|".join([t[-3:], "有文件" if d["base"] else "空", "是" if d["fresh"] else "否",
                                   "采用" if d["V"] else "拒绝/弃权" if d["fresh"] else "保留起点", *cells, delta])+"|")
    opted = [t for t in good if decisions[t]["fresh"]]
    lines += ["","## 筛选错误","","仅分析共同有分且产生不同字节的候选，不把未生成的候选当作筛选正确。","",
              "|筛选器|候选优于起点|候选同分|候选劣于起点|","|---|---:|---:|---:|"]
    for accept in (True,False):
        ids=[t for t in opted if decisions[t]["V"] == accept]
        delta=[rows[t]["P"]-rows[t]["B"] for t in ids]
        lines.append("|"+("采用" if accept else "拒绝/弃权")+"|"+
                     "|".join(str(n) for n in (sum(x>1e-8 for x in delta),sum(abs(x)<=1e-8 for x in delta),sum(x< -1e-8 for x in delta)))+"|")
    lines += ["","## 覆盖与新增用量","","|分层|固定题 / 共同有分|P 采用新件|V 采用新件|B / P / V 共同均分|","|---|---:|---:|---:|---|"]
    strata = {"有初稿":lambda t:bool(decisions[t]["base"]), "无初稿":lambda t:not decisions[t]["base"]}
    for ext in sorted({Path(u["name"]).suffix for c in m["contracts"].values() for u in c["units"]}):
        strata[ext] = lambda t, ext=ext: any(Path(u["name"]).suffix == ext for u in m["contracts"][t]["units"])
    for label,pred in strata.items():
        group=[t for t in rows if pred(t)]
        if not group:
            continue
        valid=[t for t in group if t in good]
        avgs="/".join(fmt(mean(rows[t][a] for t in valid)) if valid else "NA" for a in "BPV")
        lines.append(f"|{label}|{len(group)} / {len(valid)}|{sum(decisions[t]['P'] for t in group)}|"
                     f"{sum(decisions[t]['V'] for t in group)}|{avgs}|")
    att=[read(ROOT/"tasks"/t/"attempt.json") for t in rows]
    uas=[a["usage"] for a in att if isinstance(a.get("usage"),dict)]
    keys=("prompt_cache_hit_tokens","prompt_cache_miss_tokens","completion_tokens")
    known=[u for u in uas if all(type(u.get(k))==int for k in keys)]
    token_cols=[sum(u[k] for u in known) for k in keys]
    cost=sum(x*r for x,r in zip(token_cols,(0.15,4.5,13.5)))/1_000_000
    lines += ["", f"请求尝试：{sum(a['request_attempts'] for a in att)}/20；HTTP 200 回执：{sum(a.get('http_status')==200 for a in att)}；"
              f"工具调用返回：{sum(bool(a.get('tool_returned')) for a in att)}；有授权文件字节：{sum(bool(d['candidate']) for d in decisions.values())}；"
              f"不同字节且状态可发布：{sum(d['P'] for d in decisions.values())}。"
              f"同一候选池只计一次：{len(known)} 份完整用量回执，缓存命中/未命中/输出 token={token_cols}。"
              f"沿用历史每百万估价 0.15/4.5/13.5 元，已知部分 {cost:.4f} 元；"
              f"缺明细 {len(att)-len(known)} 次，不按零费用处理。不是账单，不含历史与协作成本。"]
    lines += ["","工时/价格加权只是敏感性分析，不代表真实节约。各共同题只计一次。评分异常保留在逐题表内；"
              "重复开发同一面板的结果不能证明在新任务上也会提高。该对照衡量生成与选择，不是多助手相对主控的净收益。"]
    if ROUND == "02":
        ws = {t:rows[t]["P" if d["W"] else "B"] for t,d in decisions.items()}
        base = mean(rows[t]["B"] for t in good)
        wavg = mean(ws[t] for t in good)
        lines += ["","## W：同一候选，再加明确的内容检查","",
                  f"采用不同字节候选 {sum(d['W'] for d in decisions.values())}/20；共同 {len(good)} 题均分 {wavg:.2f}，相对 B {wavg-base:+.2f}，相对 V {wavg-mean(rows[t]['V'] for t in good):+.2f}。",
                  "", "|题号|W 采用新件|W 官方分|", "|---|---|---:|"]
        for t,d in decisions.items():
            lines.append(f"|{t[-3:]}|{'是' if d['W'] else '否'}|"+lnk(fmt(ws[t]),rows[t]["P_path" if d["W"] else "B_path"])+"|")
        control = {}
        lines += ["","## 不动原件的对照","",lnk("预先记录的对照定义",REPORT.parent/"DEMO2-FIX20-02-COPY-CONTROL.md"),
                  "","|空起点题号|按合同仅复制源文件|P 实际发布|P 减复制|","|---|---:|---:|---:|"]
        for t,d in decisions.items():
            if d["base"]:
                continue
            cp = ROOT/"copy-control"/t/"grade.json"
            rec = read(cp)
            if rec["task"] != t or rec["policy"] != "unchanged_declared_source":
                raise ValueError("source control does not match task")
            score = num(rec["normalized"])
            if score is not None and rows[t]["P"] is not None:
                control[t] = rows[t]["P"] - score
            lines.append(f"|{t[-3:]}|"+lnk(fmt(score),cp)+f"|{fmt(rows[t]['P'])}|{fmt(control.get(t))}|")
        if control:
            lines += ["",f"原无交件组，有 {len(control)} 对分数；P 减仅复制的均分差为 {mean(control.values()):+.2f} 分。"
                      "未产生候选时 P 按实际流程保留 B，不冒充交过复制件。"]
    with REPORT.open("x",encoding="utf8") as out:
        out.write("\n".join(lines)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step",choices=("select","grade"))
    parser.add_argument("--round", choices=("01","02"), default="01")
    args=parser.parse_args()
    ROUND=args.round
    ROOT=Path(f"outputs/officeval-fix20-{ROUND}-20261125")
    DECISIONS=ROOT/"policy-decisions.json"
    REPORT=Path(f"docs/evidence/DEMO2-FIX20-{ROUND}-RESULTS-20261125.md")
    (select if args.step=="select" else grade)()
