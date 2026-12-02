"""Generate the Markdown lab notebook from manifests, artifacts and grading receipts."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import mean

PARENT=Path("outputs/officeval-core20-20261124")
RUN=Path("outputs/officeval-rwc01-20261124")
GROUPS={"初始":PARENT/"single","强单":PARENT/"self_contract","A":RUN/"A_raw",
        "B":RUN/"B_view","C":RUN/"C_isolated","D":RUN/"D_mask"}
def read(p):return json.loads(p.read_bytes())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pct(v):return "NA" if v is None else f"{100*v:.2f}"
def val(x):return "NA" if x is None else f"{x:.2f}"

def mentions_lookup(code):
    try: nodes=list(ast.walk(ast.parse(code)))
    except SyntaxError:return False
    return any(isinstance(n,ast.Call) and (getattr(n.func,"id","")=="lookup" or getattr(n.func,"attr","")=="lookup") for n in nodes)

def collect():
    m=read(GROUPS["初始"]/"manifest.json")
    ids=m["tasks"]; meta={x["id"]:x for x in m["metadata"]}
    assert len(ids)==len(set(ids))==20
    trig={k for k in ids if read(GROUPS["初始"]/k/"result.json")["status"]=="no_submission"}
    assert len(trig)==15
    rows={}; summary={}; exceptions=[]
    for name,p in GROUPS.items():
        manifest=read(p/"manifest.json")
        assert manifest["tasks"]==ids and all(manifest[f]==m[f] for f in ["model","image","dataset_revision"])
        if p.parent==RUN:
            assert manifest["protocol_sha256"]==digest(p/"protocol.md")==digest(Path("docs/evidence/DEMO2-OFFICEVAL-RWC01-PROTOCOL-20261124.md"))
            assert manifest["view_sha256"]==digest(p/"officeval_source_view.py")
            assert manifest["method_sha256"]==digest(p/"frozen-rescue.py")
        stats=Counter(); one={}; failures=[]
        def usage(u,reused=False):
            pre="shared_" if reused else ""
            stats.update({pre+"calls":1,pre+"hit":u["prompt_cache_hit_tokens"],pre+"miss":u["prompt_cache_miss_tokens"],pre+"out":u["completion_tokens"]})
        for k in ids:
            f=p/k; result=read(f/"result.json")
            g=read(p/"grader"/(k+".json"))
            assert g["execution"]==result["status"] and g["task"]==k
            for fn,h in result.get("files",{}).items():assert digest(f/"delivery"/fn)==h
            if k not in trig and name!="初始":assert result["files"]==read(GROUPS["初始"]/k/"result.json")["files"]
            s=g["normalized"]
            if s is None:
                exceptions.append((name,k,result["status"],g.get("grade_error") or result.get("error") or "无有效评分"))
            else:assert 0<=s<=1 and (result["status"]=="submitted" or s==0 and result["status"]=="no_submission")
            stats["submitted"]+=result["status"]=="submitted"
            stats["usable"]+=bool((g.get("official") or {}).get("dim1_pass"))
            one[k]=s
            for step in sorted(f.glob("step-*.json")):
                r=read(step);usage(r["usage"])
                if name not in ("初始","强单") and r.get("rc")!=0:
                    failures.append(f"{k[-3:]}/{step.stem[5:]}:{r.get('rc')}")
                if step.stem=="step-1" and name in ("A","B","C"):
                    stats["read_ok"]+=r["rc"]==0
                    stats["mentions"]+=mentions_lookup(r["code"])
                    stats["with_ok"]+=mentions_lookup(r["code"]) and r["rc"]==0
                    stats["clip"]+=r["rc"]==0 and len(r["output"])>6000
            if (f/"read-reuse.json").exists():
                q=read(f/"read-reuse.json")
                assert q["sha256"]==digest(GROUPS["C"]/k/"step-1.json")
                usage(q["usage"],True)
        rows[name]=one
        def metric(items,weight=None):
            if any(one[k] is None for k in items):return None
            return 100*sum(one[k]*(meta[k][weight] if weight else 1) for k in items)/sum(meta[k][weight] if weight else 1 for k in items)
        summary[name]=dict(stats=stats,avg=metric(ids),conditional=metric(trig),hours=metric(ids,"human_labor_time"),price=metric(ids,"task_price_proxy"),failures=failures)
    return ids,trig,meta,rows,summary,exceptions

def make():
    ids,trig,meta,rows,sums,exceptions=collect()
    put=[]
    def line(s=""):put.append(s)
    def cost(v,p=""):return (v[p+"hit"]*.15+v[p+"miss"]*4.5+v[p+"out"]*13.5)/1e6
    line("# RWC-01 | OfficeVal 定向读取与独立助手实验记录");line()
    line("日期：2026-11-24。所有组均从真实运行回执生成本表。协议、历史基线和失败项不覆盖。")
    line("入口：[冻结协议](DEMO2-OFFICEVAL-RWC01-PROTOCOL-20261124.md) · [轮次总账](DEMO2-OFFICEVAL-EXPERIMENT-INDEX.md) · [运行目录](../../outputs/officeval-rwc01-20261124)");line()
    line("## 本轮改动与控制");line()
    line("- 初始 = 原始单主控。强单 = 上轮保留完整历史的写、写、复查。A/B/C/D 则固定为读、写、复查，每个触发任务 3 个逻辑槽。前两组是既有运行，不重复计费。")
    line("- A：主控带完整历史，用普通 Python 读。B：同 A，额外开放按位置检索的工具。C：只把读者改为不带旧轨迹的同款模型。D：复用 C 的读取回执，仅遮蔽成功读取的输出。D 的写作是新生成，不是沿用 C 的交件。")
    line("- 只在原始单主控未交件的 15 题上干预；另 5 题复用文件并核对 SHA-256。所有写作者都带相同旧历史，只收到本次调查输出，不继承调查沙箱。只在调用时做有界文本索引，没有新增训练或离线 API 建库。")
    line("- 工具上限：每文件最多 12,000 条；PPT 含备注、Excel 每页至多 250 行×48 列、PDF 前 80 页、DOCX 段落与表行。返回条数至多 30；交接最多 6,000 字符。媒体不作视觉识别。")
    line("- 写作提示、结构门和候选选择沿用旧实验：可读候选文件数优先，平手选较晚版本。独立评分只看最终文件，不给作者反馈。工时和价格仅用于评估。");line()
    line("## 总指标");line()
    line("|组|20 题均分 /100|15 题触发均分 /100|工时加权 %|价格加权 %|交件|通过可用性|评分覆盖|")
    line("|---|---:|---:|---:|---:|---:|---:|---:|")
    for a,r in sums.items():
        t=r["stats"];line(f"|{a}|{val(r['avg'])}|{val(r['conditional'])}|{val(r['hours'])}|{val(r['price'])}|{t['submitted']}|{t['usable']}|{sum(v is not None for v in rows[a].values())}/20|")
    line();line("加权率 = 100 × Σ(归一化得分 × 官方题目权重) / Σ权重。未交件计 0；缺评分不补零，对应全组均值为 NA。不是实际节省的人工工时或收入。")
    line();line("## 配对差异");line()
    line("|对比（前减后）|测什么|平均分差|胜 / 平 / 负|可配对题|");line("|---|---|---:|---|---:|")
    for a,b,reason in [("B","A","工具与提示"),("C","B","相同工具，读取上下文隔离"),("C","D","读取回执对作者可见"),("C","强单","委派与多写一次"),("A","强单","留一次读取或多写一次")]:
        diff=[rows[a][k]-rows[b][k] for k in ids if rows[a][k] is not None and rows[b][k] is not None]
        wins=sum(x>1e-9 for x in diff);loss=sum(x< -1e-9 for x in diff)
        line(f"|{a}−{b}|{reason}|{100*mean(diff):+.2f}|{wins} / {len(diff)-wins-loss} / {loss}|{len(diff)}|")
    line();line("## 逐题数据");line()
    line("|题号|是否干预|人工分钟|价格代理（元）|初始|强单|A|B|C|D|");line("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k in ids:
        line(f"|{k[-3:]}|{'是' if k in trig else '否，沿用'}|{meta[k]['human_labor_time']}|{meta[k]['task_price_proxy']}|"+"|".join(pct(rows[a][k]) for a in GROUPS)+"|")
    line();line("## 调用与成本");line()
    line("|组|实际调用|复用调用|实际命中输入 token|实际未命中输入 token|实际输出 token|本组实际调用估价（元）|计入复用后同路线估价（元）|")
    line("|---|---:|---:|---:|---:|---:|---:|---:|")
    for a,r in sums.items():
        v=r["stats"];line(f"|{a}|{v['calls']}|{v['shared_calls']}|{v['hit']}|{v['miss']}|{v['out']}|{cost(v):.4f}|{cost(v)+cost(v,'shared_'):.4f}|")
    new=[sums[a]["stats"] for a in "ABCD"]
    line();line(f"本轮新增共 {sum(t['calls'] for t in new)} 次有 usage 回执的调用，按既有普通低价口径估算 {sum(cost(t) for t in new):.4f} 元。初始和强单行是历史开销。D 的复用不二次付款。")
    line("每百万命中、未命中、输出 token 分别按 0.15、4.5、13.5 元折算；不等于账单，不含机器、无回执重试。不同路线调用次数可比，不代表 token 相等。")
    line();line("## 读取与失败诊断");line()
    line("|组|读取退出 0 /15|代码含 lookup 调用|其中退出 0|成功但 stdout 超过交接上限|");line("|---|---:|---:|---:|---:|")
    for a in "ABC":
        t=sums[a]["stats"];line(f"|{a}|{t['read_ok']}|{t['mentions']}|{t['with_ok']}|{t['clip']}|")
    line();line("lookup 统计是 AST 调用点，不证明该分支执行、更不证明作者采用。退出 0 不代表拿到了正确证据。D 沿用 C：读取失败的任务两边均只获相同失败提示。")
    for a in "ABCD":
        line(f"- {a} 非零退出（题号/调用步:退出码）："+("、".join(sums[a]["failures"]) or "无"))
    line("- 缺失/不可评分："+("；".join(map(str,exceptions)) or "无"))
    line();line("## 复现与边界");line()
    m=read(GROUPS["A"]/"manifest.json")
    for f in ("model","image","dataset_revision","baseline_sha256","protocol_sha256","method_sha256","view_sha256"):
        line(f"- {f}: `{m[f]}`")
    line("- 生成器：[运行入口](../../scripts/experiments/officeval_transfer.py)、[交接逻辑](../../scripts/experiments/officeval_contract_agent.py)、[定向读取](../../scripts/experiments/officeval_source_view.py)。每组目录另有冻结代码、manifest、逐步工具回执及独立 grader JSON。")
    line("- 运行：WSL 下从项目根目录执行下方命令，输出根应为空的新目录，C 必须在 D 前完成。Windows 端使用已安装官方评分依赖的解释器。")
    line("\n```text\npython3 scripts/experiments/officeval_transfer.py <A_raw|B_view|C_isolated|D_mask> <new-root>\npython scripts/experiments/officeval_score_lab.py <new-root>/<arm> outputs/officeval-full-20261123/upstream\npython scripts/experiments/officeval_rwc_record.py <new-md-path>\n```")
    line("最后一行按当前冻结运行目录重新核验和生成 Markdown，不用于读取其他运行目录。生成报告拒绝覆盖已有文件。")
    line("- 非随机开发面板、每题每组一次。比较配对的是题与旧历史，不是采样随机数。未测独立助手在所有办公任务上的泛化、实际返工或生产执行效果。")
    return "\n".join(put)+"\n"

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path)
    args=p.parse_args();content=make()
    with args.output.open("x",encoding="utf8") as f:f.write(content)
