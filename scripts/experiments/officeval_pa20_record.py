"""Joint six-policy table, including physical transport-recovery overhead."""
import argparse
from collections import Counter
import csv
from pathlib import Path
from statistics import mean

from officeval_wo02_record import collect_arm, fmt, pair, price, read_json, sha256, usage


def costs(paths):
    c=Counter()
    for p in paths:
        u=read_json(p)["usage"]
        assert u is not None
        c.update(usage(u))
    return price(c)


def main(base,patch,output):
    base,patch=base.resolve(),patch.resolve()
    m=read_json(base/"manifest.json")
    other=read_json(patch/"manifest.json")
    for key in ("tasks","contracts","inputs","image","model","metadata"):
        assert m[key]==other[key]
    tasks=m["tasks"]; contracts=m["contracts"]; arms=("B","S","R","D","PA","PAD")
    rows={}; logs={}; receipts={}
    for root in (base,patch):
        manifest=read_json(root/"manifest.json")
        for file,h in manifest["methods"].items():
            assert sha256(root/"method"/file)==h
        for k in tasks:
            assert sha256(root/"traces"/k/"evidence.json")==sha256(base/"traces"/k/"evidence.json")
    for a in arms:
        root=patch if a in ("PA","PAD") else base
        rows[a],_,rs,issues=collect_arm(root,a,tasks,contracts)
        assert not issues,issues
        logs[a]={k:read_json(root/a/k/"result.json") for k in tasks}
        receipts[a]=set(rs)
    active=[k for k in tasks if contracts[k]["kind"]=="independent"]
    for k in set(tasks)-set(active):
        for a,b in (("S","R"),("S","D"),("PA","PAD")):
            assert logs[a][k]["files"]==logs[b][k]["files"] and logs[a][k]["steps"]==logs[b][k]["steps"]
    combined=output.with_suffix(".csv")
    with combined.open("x",newline="",encoding="utf-8-sig") as f:
        w=csv.writer(f)
        w.writerow(["题号","分组","路线","官方分/100","执行状态","交件数","应交件数","收齐","官方可用性","逻辑调用数"])
        for k in tasks:
            for a in arms:
                r=rows[a][k]
                w.writerow([k,contracts[k]["kind"],a,fmt(r["score"]),r["status"],len(r["files"]),len(r["expected"]),
                            r["complete"],r["dim1"],len(r["steps"])])
    out=["# OfficeVal 20 题 | 六路线逐题总表","",
         "B 常规单主控；S 带文件检查的单主控；R 同工具但逐件重置上下文；D 同工具按所有权并行；PA 单主控提交文件修改函数；PAD 采用同一修改动作的按文件委派。","",
         f"[下载完整机器可读表]({combined.name}) · [动作试验协议](DEMO2-OFFICEVAL-PATCH20-PROTOCOL-20261124.md) · [首轮四臂记录](DEMO2-OFFICEVAL-WO02-RESULTS-20261124.md) · [004 零分复核](DEMO2-OFFICEVAL-004-ZERO-AUDIT-20261124.md)","","|题号|类别|B|S|R|D|PA|PAD|PA、PAD 收件/应交|","|---|---|---:|---:|---:|---:|---:|---:|---|"]
    for k in tasks:
        out.append(f"|{k[-3:]}|{contracts[k]['kind']}|"+"|".join(fmt(rows[a][k]["score"]) for a in arms)+
                   "|"+", ".join(f"{len(rows[a][k]['files'])}/{len(rows[a][k]['expected'])}" for a in ("PA","PAD"))+"|")
    out+=["","|路线|可评|均分|工时加权|价格加权|收齐|过可用性|正分|逻辑调用|折算元|","|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    metadata={x["id"]:x for x in m["metadata"]}
    for a in arms:
        full=[k for k in tasks if rows[a][k]["score"] is not None]
        def weighted(key):
            weights={k:metadata[k][key] if key else 1 for k in full}
            return fmt(sum(rows[a][k]["score"]*v for k,v in weights.items())/sum(weights.values())) if full else "NA"
        out.append(f"|{a}|{len(full)}/20|{weighted(None)}|{weighted('human_labor_time')}|{weighted('task_price_proxy')}|"
                   f"{sum(r['complete'] for r in rows[a].values())}|{sum(bool(r['dim1']) for r in rows[a].values())}|"
                   f"{sum(rows[a][k]['score']>0 for k in full)}|{len(receipts[a])}|{costs(receipts[a]):.4f}|")
    out+=["","|配对比较|题群|配对数|均分差（点）|胜/平/负|","|---|---|---:|---:|---|"]
    for l,r in (("B","S"),("S","R"),("R","D"),("S","PA"),("B","PA"),("D","PAD"),("PA","PAD")):
        for label,g in (("全部",tasks),("独立写",active)):
            n,d,wtl=pair(rows,l,r,g)
            out.append(f"|{r} − {l}|{label}|{n}|{fmt(d)}|{'/'.join(map(str,wtl))}|")
    # Only count duplicated frozen physical paths once. Discarded attempts may also have usage receipts.
    parent=Path(m["recovery_parent"])
    discarded=[]
    new=[]; old=[]
    for p in (base/"traces").rglob("step-*.json"):
        rel=p.relative_to(base); _,k,a,*_=rel.parts
        if (base/a/k/"reuse-parent.json").exists():
            assert sha256(p)==sha256(parent/rel)
            old.append(p)
        else:
            new.append(p)
    for p in (parent/"traces").rglob("step-*.json"):
        _,k,a,*_=p.relative_to(parent).parts
        if not (base/a/k/"reuse-parent.json").exists():discarded.append(p)
    ps=list((patch/"traces").rglob("step-*.json"))
    out+=["","## 用量与可复核材料","",
          f"WO-02：保留原回执 {len(old)} 次，补跑新回执 {len(new)} 次，另有不完整轨迹产生但未入最终策略的 {len(discarded)} 次（{costs(discarded):.4f} 元）。"
          f" PA-20 新增 {len(ps)} 次（{costs(ps):.4f} 元）。合计有用量回执 {len(old+new+discarded+ps)} 次，约 {costs(old+new+discarded+ps):.4f} 元。"
          "失败请求没有用量回执时不计；沿用历史单价估算，不是账单。","",
          f"[首次 TLS 故障现场](../../outputs/{parent.name}) · [WO-02 完整记录](../../outputs/{base.name}) · [PA-20 完整记录](../../outputs/{patch.name})。"
          "每个方法的代码及协议在 method/ 冻结，每份交件都有文件哈希。结构收齐与官方可用性是不同的判据。"
          "一个配置只生成一次；17 题路由不触发时复用是设计事实，不是独立重复。工时、价格只用作权重，未测真人返工。"]
    with output.open("x",encoding="utf8") as f:f.write("\n".join(out)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("base","patch","output"):p.add_argument(n,type=Path)
    args=p.parse_args();main(args.base,args.patch,args.output)
