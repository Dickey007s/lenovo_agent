"""Describe the frozen control paths; never run a writer or select an artifact by grade."""
import argparse
from collections import Counter
from pathlib import Path

from officeval_rg20 import read


def main(root, report):
    m=read(root/"manifest.json"); ts=m["tasks"]
    s=read(root/"selection.json")
    plan={t:read(root/"plans"/(t+".json")) for t in ts}
    rec={(a,t):read(root/a/t/"result.json") for t in ts for a in "FBGSD"}
    gr={(a,t):read(root/a/"grader"/(t+".json")) for t in ts for a in "FBGSD"}
    def score(a,t):
        x=gr[a,t]["normalized"]
        return None if x is None else x*100
    def diff(a,b,t):
        return score(a,t)-score(b,t) if None not in (score(a,t),score(b,t)) else None
    def number(n):
        return "NA" if n is None else f"{n:.2f}"
    label=lambda t:t.removeprefix("officeval_")
    compiled=sum(len(p["checks"]) for p in plan.values())
    rejected=sum(len(p["rejected"]) for p in plan.values())
    changes=[t for t in ts if rec["B",t]["files"]!=rec["G",t]["files"] and
             all(rec[a,t]["status"]!="infrastructure_error" for a in "BG")]
    ds=[t for t in ts if rec["D",t].get("reused") is None and rec["D",t]["status"]!="infrastructure_error"]
    rs=[diff("B","G",t) for t in changes if diff("B","G",t) is not None]
    text=["# HG20：验收覆盖、拒收代价与费用", "",
          f"资格池 {s['eligible']} 题。20 题原件家族：{dict(Counter(x[0] for x in s['strata'].values()))}。"
          f"含 {len(set(x[2] for x in s['strata'].values()))} 个领域。规划器产出 {compiled+rejected} 个候选内容检查，"
          f"编译通过 {compiled}，拒绝 {rejected}；{sum(not p['checks'] and not p['rejected'] for p in plan.values())} 题没有候选。"
          f"{sum(p['filename_fallback'] for p in plan.values())} 题规划未给出可用目标，采用同一文件名回退。", "",
          f"已确认失败包只按实际审计触发，不可判不等于用户要求已通过。S 在 {sum(bool(rec['S',t]['steps']) for t in ts)} 题实际调用，"
          f"D 在 {len(ds)} 题存在可独立委派机会。其余复用 S 或首稿。如 D 为零机会，条件效应不可估计，而非得到零收益的独立试验。", "",
          f"G 与 B 使用完全相同的修改提案。两者最终文件不同的有 {len(changes)} 题，其中 {len(rs)} 题有成对分数。"
          f"拒收相对于 B 错失提分 {sum(d>0 for d in rs)} 题，避免降分 {sum(d<0 for d in rs)} 题，"
          f"分数相同 {sum(d==0 for d in rs)} 题。这是对此批已生成候选的计数，不是线上错误率。", "",
          "|题号|可编译语义检查/被拒候选|F 结构已过/总数|B−F|G−B|S−F|D−S|", "|---|---:|---:|---:|---:|---:|---:|"]
    for t in ts:
        checks=[r for r in rec["F",t].get("after",[]) if r["id"].startswith("package.")]
        p=plan[t]
        text.append("|"+"|".join([label(t),f"{len(p['checks'])}/{len(p['rejected'])}",
                    f"{sum(v['state']=='pass' for v in checks)}/{len(checks)}",
                    *[number(diff(a,b,t)) for a,b in (("B","F"),("G","B"),("S","F"),("D","S"))]])+"|")
    text+=["","## 实际新增调用", "",
           "按本地唯一响应回执计。G 只重放；D 复用不重复计费。估算沿用项目既有每百万 token 命中 0.15、未命中 4.5、输出 13.5 元的口径，非账单。", "",
           "|用途|响应数|缓存命中|未命中|输出|估算元|","|---|---:|---:|---:|---:|---:|"]
    agg=[]
    for a in ["共同规划",*"FBGSD"]:
        if a=="共同规划":
            use=[p["usage"] for p in plan.values()]
        else:
            use=[read(step)["usage"] for step in root.glob("traces/*/"+a+"/*/proposal-*.json")]
        agg.extend(use)
        def us(xs):
            h,miss,out=(sum((x or {}).get(n,0) for x in xs) for n in ("prompt_cache_hit_tokens","prompt_cache_miss_tokens","completion_tokens"))
            return f"{len(xs)}|{h}|{miss}|{out}|{(h*.15+miss*4.5+out*13.5)/1e6:.4f}"
        text.append(f"|{a}|{us(use)}|")
    text+=["|合计|"+us(agg)+"|","","本轮没有真人工时实测，也不含编写检查器的人力。"
           "分数仅评给定办公指令后的文件执行；不能与不同题目的 RG20 均分直接相减。"]
    with report.open("x",encoding="utf8") as f:f.write("\n".join(text)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("report",type=Path)
    args=p.parse_args();main(args.root,args.report)
