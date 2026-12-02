"""Join frozen receipt labels to scores only after annotators are finished."""
import csv
import hashlib
from collections import Counter
from pathlib import Path
from statistics import mean
from officeval_blind_receipts import ROOT, RWC, read

EVID=Path("docs/evidence")
LABELS=EVID/"DEMO2-RWC01-BLIND-LABELS-20261124.tsv"
def main():
    key=read(ROOT/"key.json")
    with LABELS.open(encoding="utf8") as f: labels={r["id"]:r for r in csv.DictReader(f,delimiter="\t")}
    assert set(key)==set(labels) and len(key)==45
    arms=("A_raw","B_view","C_isolated")
    graded={}
    for arm in (*arms,"D_mask"):
        keys=read(RWC/arm/"manifest.json")["tasks"]
        graded[arm]={k:read(RWC/arm/"grader"/(k+".json"))["normalized"] for k in keys}
        assert len(keys)==20 and all(isinstance(s,(int,float)) and 0<=s<=1 for s in graded[arm].values())
    lookup={}
    for rid,v in key.items():
        a,k=v["arm"],v["task"]
        src=RWC/a/k/"step-1.json"
        assert hashlib.sha256(src.read_bytes()).hexdigest()==v["receipt_sha256"]
        code=labels[rid]["final_QLN"]
        assert code in ("000","100","10?","110","11?","111")
        lookup[a,k]=code
    doc=["# 回执盲审结果 | RWC-01-A","",
         "[口径与局限](DEMO2-RWC01-BLIND-RULES-20261124.md) · [揭盲前的标签与校订说明](DEMO2-RWC01-BLIND-LABELS-20261124.tsv) · [上轮评分](DEMO2-OFFICEVAL-RWC01-RESULTS-20261124.md)","",
         "本轮未生成新的办公文件，也没有调用实验供应商 API。下表中的分数均来自已经冻结的 RWC-01，不是新增实跑结果。",
         "","## 全部 45 份消息","","|组|回执|有任务相关信息 Q|相关且可定位 QL|可定位且确认新增 QLN|增量不确定|","|---|---:|---:|---:|---:|---:|"]
    for a in (*arms,"合计"):
        cs=[c for (arm,k),c in lookup.items() if a in ("合计",arm)]
        doc.append(f"|{a}|{len(cs)}|{sum(c[0]=='1' for c in cs)}|{sum(c[:2]=='11' for c in cs)}|{cs.count('111')}|{sum(c[-1]=='?' for c in cs)}|")
    doc+=["","## 同题传递与遮蔽","","只比较有完整 C/D 配对的 15 题。Δ = 可见回执时的外部分数 − 遮蔽同一回执时的外部分数（百分点）。题目难度不同，写作采样也不同；下面只是描述关联，不是干预效应。","",
          "|C 的回执|题数|平均 Δ|胜/平/负|","|---|---:|---:|---|"]
    cd={k:(graded["C_isolated"][k]-graded["D_mask"][k])*100 for a,k in lookup if a=="C_isolated"}
    for title,test in [("相关且可定位",lambda c:c[:2]=="11"),("其他",lambda c:c[:2]!="11"),("其中确认有新增信息",lambda c:c=="111")]:
        ds=[v for k,v in cd.items() if test(lookup["C_isolated",k])]
        w=sum(v>1e-8 for v in ds);l=sum(v< -1e-8 for v in ds)
        metric=f"{mean(ds):+.2f}" if ds else "NA"
        doc.append(f"|{title}|{len(ds)}|{metric}|{w}/{len(ds)-w-l}/{l}|")
    keep=[k for k in cd if lookup["C_isolated",k]=="111"]
    replay=[graded["C_isolated" if k in keep else "D_mask"][k] for k in keys]
    doc+=["",f"严格回放只放行 {len(keep)}/15 条独立助手消息；20 题拼接均分 {100*mean(replay):.2f}，全传为 {100*mean(graded['C_isolated'].values()):.2f}，全遮蔽为 {100*mean(graded['D_mask'].values()):.2f}。若放行量极少，不以此均分主张可以筛出有效委派。",
          "","## 逐条核对","","初评与校订写为 Q/L/N 三位编码，? 是未知。分数按 0–100 计；同一任务在其他组也会出现，45 行不是 45 道独立试题。","",
          "|匿名号|组|原题|初评|校订|该组分数|说明|","|---|---|---:|---|---|---:|---|"]
    for rid,r in sorted(labels.items()):
        v=key[rid];a=v["arm"];k=v["task"]
        doc.append(f"|{rid}|{a}|{k[-3:]}|{r['primary_QLN']}|{r['final_QLN']}|{graded[a][k]*100:.2f}|{r['reason']}|")
    doc+=["",f"标签文件 SHA-256：`{hashlib.sha256(LABELS.read_bytes()).hexdigest()}`。初评和校订有 {sum(r['primary_QLN']!=r['final_QLN'] for r in labels.values())} 行不同；不能解释成标注员一致率。","",
          "复核：包由 `scripts/experiments/officeval_blind_receipts.py` 构建；本表由 `scripts/experiments/officeval_blind_summary.py` 校验回执哈希后生成。原回执、冻结标签以及失败案例均保留。"]
    with (EVID/"DEMO2-RWC01-BLIND-RESULTS-20261124.md").open("x",encoding="utf8") as f:f.write("\n".join(doc)+"\n")
if __name__=="__main__":main()
