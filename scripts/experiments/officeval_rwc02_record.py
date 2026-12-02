"""Summarize the frozen natural and forced strata separately; no missing-as-zero."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean
import sys

BASE=Path("outputs/officeval-core20-20261124")
CHANNELS=("H_reminder","S_self","I_independent")
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def usages(paths):
    c=Counter()
    for p in paths:
        u=read(p)["usage"]
        c.update(n=1,hit=u["prompt_cache_hit_tokens"],miss=u["prompt_cache_miss_tokens"],out=u["completion_tokens"])
    return c
def price(c):return (c["hit"]*.15+c["miss"]*4.5+c["out"]*13.5)/1e6
def fmt(s):return "NA" if s is None else f"{s*100:.2f}"
def esc(s):return " ".join(s.split()).replace("|","／")

def section(root,forced):
    qdir=root/"questions"; frozen=read(qdir/"frozen.json"); meta=read(BASE/"single"/"manifest.json")
    weights={r["id"]:r for r in meta["metadata"]};man=read(root/CHANNELS[0]/"manifest.json")
    ids=man["tasks"];q={k:read(qdir/(k+".json")) for k in frozen}
    assert all(sha(qdir/(k+".json"))==h for k,h in frozen.items())
    sc={}; statuses={}; used={}; shared={}; excerpts={}; receipts={}; flags={}
    used["提问"]=usages(qdir.glob("officeval_*.json"))
    for a in CHANNELS:
        p=root/a; m=read(p/"manifest.json")
        assert m["tasks"]==ids and m["question_set_sha256"]==sha(qdir/"frozen.json") and sha(p/"protocol.md")==m["protocol_sha256"]==sha(qdir/"protocol.md")
        assert sha(p/"frozen-rescue.py")==m["method_sha256"] and sha(p/"officeval_source_view.py")==m["view_sha256"]
        used[a]=usages(p.glob("officeval_*/step-*.json"))
        reused=[]
        sc[a]={};statuses[a]={}
        for k in ids:
            r=read(p/k/"result.json");g=read(p/"grader"/(k+".json"))
            assert g["task"]==k and g["execution"]==r["status"]
            for n,h in r.get("files",{}).items():assert sha(p/k/"delivery"/n)==h
            if k not in q:assert r["files"]==read(BASE/"single"/k/"result.json")["files"]
            if a!="H_reminder" and q.get(k,{}).get("decision")=="ready":
                original=read(root/"H_reminder"/k/"result.json")
                assert r["status"]==original["status"] and r.get("files")==original.get("files")
                reused.extend((root/"H_reminder"/k).glob("step-*.json"))
            score=g["normalized"];sc[a][k]=score;statuses[a][k]=(r["status"],bool((g.get("official") or {}).get("dim1_pass")))
            step=p/k/"step-1.json"
            if step.exists():
                obs=read(step);receipts[a,k]=obs["rc"];excerpts[a,k]=esc(obs["output"])[:155]
            flags[a,k]=[f"{s.stem}:{read(s)['rc']}" for s in sorted((p/k).glob("step-*.json")) if read(s)["rc"]!=0]
        shared[a]=usages(reused)
    counts=Counter(c["decision"] for c in q.values())
    ask=[k for k,c in q.items() if c["decision"]=="ask"]
    prev="旧强单";sc[prev]={k:read(BASE/"self_contract"/"grader"/(k+".json"))["normalized"] for k in ids}
    out=[];add=out.append
    add("## "+("02F：分层七题强制核验（追加）" if forced else "02：20 题自然提问"))
    add(f"共 {len(ids)} 题；提问卡 {len(q)} 张：ask {counts['ask']}、ready {counts['ready']}、invalid {counts['invalid']}。旧 stdout 逐字引用回查成功 {sum(bool(c.get('prior_step')) for c in q.values())} 张。ready 共用同一次生成。")
    add("|路线|有效评分|有文件|通过可用性|有效题均分 /100|工时加权 %¹|价格加权 %¹|全题均分范围²|")
    add("|---|---:|---:|---:|---:|---:|---:|---:|")
    for a in CHANNELS:
        good=[k for k in ids if sc[a][k] is not None]
        weighted=lambda f:sum(sc[a][k]*weights[k][f] for k in good)/sum(weights[k][f] for k in good)
        lo=sum(sc[a][k] for k in good)/len(ids);hi=lo+(len(ids)-len(good))/len(ids)
        add(f"|{a}|{len(good)}/{len(ids)}|{sum(s[0]=='submitted' for s in statuses[a].values())}|{sum(s[1] for s in statuses[a].values())}|{fmt(mean(sc[a][k] for k in good))}|{fmt(weighted('human_labor_time'))}|{fmt(weighted('task_price_proxy'))}|{fmt(lo)}–{fmt(hi)}|")
    add("¹ 仅在有评分的同一分母上归一化，不是实际节约的人工。² 把缺失分别设为 0/100 仅求界，不作点估计。无交件且正常结束的任务为 0。")
    add("|配对差值|共评题|均分差|胜/平/负|仅 ask 均差|")
    add("|---|---:|---:|---|---:|")
    for a,b in [(CHANNELS[2],CHANNELS[1]),(CHANNELS[1],CHANNELS[0]),(CHANNELS[2],CHANNELS[0]),(CHANNELS[0],prev),(CHANNELS[2],prev)]:
        d={k:(sc[a][k]-sc[b][k])*100 for k in ids if sc[a][k] is not None and sc[b][k] is not None}
        w=sum(x>1e-8 for x in d.values());l=sum(x< -1e-8 for x in d.values());sub=[d[k] for k in ask if k in d]
        add(f"|{a} − {b}|{len(d)}|{mean(d.values()):+.2f}|{w}/{len(d)-w-l}/{l}|"+(f"{mean(sub):+.2f}" if sub else "NA")+"|")
    add("|原题|操作意图|触发|旧强单|H|S|I|");add("|---|---|---|---:|---:|---:|---:|")
    for k in ids:
        add(f"|{k[-3:]}|{weights[k]['operation_intent']}|{q.get(k,{}).get('decision','已有交件')}|"+"|".join(fmt(sc[a][k]) for a in (prev,*CHANNELS))+"|")
    add("**冻结卡片**（按供应商原文；ready 不查源，不能当作任务已完成）：")
    add("|题号|状态|问题 / 下一次编辑|历史引用所在步|");add("|---|---|---|---:|")
    for k,c in sorted(q.items()):
        content=c.get("question","") if c["decision"]=="ask" else c.get("next_edit","未取得有效结构；原记录未保存失败子类")
        add(f"|{k[-3:]}|{c['decision']}|{esc(content)}|{c.get('prior_step') or '无'}|")
    if ask:
        add("**读取与写入回执**：仅作运行诊断；退出 0 不是事实正确或被采用的证据。")
        add("|题号|S 读退出|I 读退出|H / S / I 非零步骤（不含共享提问）|");add("|---|---:|---:|---|")
        for k in ask:add(f"|{k[-3:]}|{receipts.get((CHANNELS[1],k),'NA')}|{receipts.get((CHANNELS[2],k),'NA')}|"+' / '.join(', '.join(flags[a,k]) or '无' for a in CHANNELS)+"|")
    add("|环节|实际新增调用|缓存命中输入|未命中输入|输出 token|本轮新增估价 元|单走该路线调用³|单走该路线估价 元³|")
    add("|---|---:|---:|---:|---:|---:|---:|---:|")
    for a,c in used.items():
        policy=(used["提问"]+c+shared[a]) if a in shared else c
        add(f"|{a}|{c['n']}|{c['hit']}|{c['miss']}|{c['out']}|{price(c):.4f}|{policy['n']}|{price(policy):.4f}|")
    total=sum(used.values(),Counter())
    add(f"本阶段实际新增 {total['n']} 次，估价 {price(total):.4f} 元。³ 单走某路线按一次提问及该路线必要的读写回执计数，含 ready 共用的 H 轨迹；不含早已产生的基线历史。")
    add(f"可追溯：[冻结问题](../../{qdir.as_posix()}/frozen.json) · [运行目录](../../{root.as_posix()})。模型 `{man['model']}`，源数据 `{man['dataset_revision']}`；镜像、实际脚本哈希在各 manifest。")
    body="\n\n".join(out).replace("|\n\n|","|\n|")
    for header in ("|原题|","|环节|"):
        body=body.replace("\n"+header,"\n\n"+header)
    return body,total

def main(path):
    a,n=section(Path("outputs/officeval-rwc02-20261124"),False)
    b,f=section(Path("outputs/officeval-rwc02f-20261124"),True)
    total=n+f
    doc=f"""# RWC-02 / 02F：冻结同一个问题后三路怎么交付

2026-11-24。H = 旧历史提醒，不单独检索；S = 同款模型带全历史自查；I = 同款模型不开旧轨迹、只带问题与共同提醒查源。三个作者都保留旧历史。写作与复查允许读原件。旧强单是原先“写、写、查”，非本轮随机对照。

[自然协议](DEMO2-OFFICEVAL-RWC02-PROTOCOL-20261124.md) · [追加诊断协议](DEMO2-OFFICEVAL-RWC02F-PROTOCOL-20261124.md) · [论文依据](../research/DEMO2-RWC02-ICLR-NEURIPS-20261124.md)

{a}

{b}

## 总用量与限制

两个阶段去重后取得 {total['n']} 次用量回执，命中输入 {total['hit']}、未命中输入 {total['miss']}、输出 {total['out']} token。沿用先前普通低价档（每百万分别 0.15 / 4.5 / 13.5 元）折算约 {price(total):.4f} 元，不是账单。自然组 015、055 的冻结卡片无效；074 的作者连接中断，无用量回执的请求不计入估价。

运行顺序：先用 officeval_writer_questions.py 生成卡片与原文哈希；再用 officeval_transfer.py 执行 H、S、I；自然组 ready 须先有 H。追加阶段两个生成入口都加 --forced。按 arm 使用 officeval_score_lab.py 运行独立评分。用 officeval_rwc02_record.py 从不可变原始回执重新生成本表；拒绝覆盖已有文件。所有入口在 scripts/experiments/ 下。

一次生成、单开发面板；条件比较与强制核验不证明自然系统会主动求助。问题可能含既有猜测，独立仅指读取上下文隔离，不是盲于问题。未验证用户真实返工时间或未见任务泛化。
"""
    with path.open("x",encoding="utf8") as stream:stream.write(doc)
if __name__=="__main__":main(Path(sys.argv[1]))
