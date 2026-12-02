"""Audit all CR-01 artifacts and produce its immutable Markdown score ledger."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


def read(p):
    return json.loads(p.read_bytes())


def files(folder):
    return {p.name:sha256(p.read_bytes()).hexdigest() for p in folder.iterdir() if p.is_file()}


def show(x):
    return "NA" if x is None else f"{100*x:.2f}"


def main(root, output):
    m=read(root/"manifest.json")
    assert files(root/"method")==m["frozen"]
    ids=m["tasks"]
    arms=("B","T","S","I")
    scores={}
    logs={}
    costs={a:Counter() for a in arms}
    rows=[]
    meta={k:read(Path("outputs/ov-full-data/tasks")/(k+".json")) for k in ids}
    for k in ids:
        assert files(Path(m["parents"][k])/"delivery")==m["drafts"][k]
        for a in arms:
            folder=root/a/k
            outcome=read(folder/"result.json")
            g=read(root/a/"grader"/(k+".json"))
            r=read(folder/"repair.json")
            logs[k,a]=r
            scores[k,a]=g["normalized"]
            assert g["execution"]==outcome["status"] and g["task"]==k
            if outcome["status"]=="submitted":
                assert files(folder/"delivery")==outcome["files"]
                if not r["accepted"]:
                    assert outcome["files"]==m["drafts"][k]
            for i,p in enumerate(r["attempts"],1):
                assert p["files"]==files(folder/f"proposal-{i}")
            for p in folder.glob("step-*.json"):
                u=read(p)["usage"]
                costs[a].update(n=1,hit=u["prompt_cache_hit_tokens"],miss=u["prompt_cache_miss_tokens"],out=u["completion_tokens"])
            attempt=["通过" if p["accepted"] else "未采用" for p in r["attempts"]]
            rows.append(f"|{k[-3:]}|{a}|{('是' if r['trigger'] else '否')}|{' → '.join(attempt) or '无'}|{outcome['status']}|{show(g['normalized'])}|")
    text=["# CR-01：冻结初稿，针对一个约束做配对修复","",
          "[运行前协议](DEMO2-OFFICEVAL-CONSTRAINT-REPAIR-PROTOCOL-20261124.md) · [运行清单与脚本指纹](../../"+root.as_posix()+"/manifest.json)。B 不修、T 工具、S 历史作者、I 隔离助手。每个交件由同一版本的官方评分器独立打分。","","|题号|路线|初稿有失败项|提案顺序|最终文件状态|官方分 /100|","|---|---|---|---|---|---:|",*rows,"",
          "|路线|评分题|采用修订|均分|工时加权分|价格加权分|新增用量回执|命中/未命中/输出 token|估价（元）|","|---|---:|---:|---:|---:|---:|---:|---|---:|"]
    for a in arms:
        keys=[k for k in ids if scores[k,a] is not None]
        c=costs[a]
        def weighted(field=None):
            ws={k:(meta[k][field] if field else 1.) for k in keys}
            return sum(scores[k,a]*ws[k] for k in keys)/sum(ws.values()) if keys else None
        estimate=(.15*c["hit"]+4.5*c["miss"]+13.5*c["out"])/1e6
        text.append(f"|{a}|{len(keys)}/{len(ids)}|{sum(logs[k,a]['accepted'] for k in ids)}|{show(weighted())}|{show(weighted('human_labor_time'))}|{show(weighted('task_price_proxy'))}|{c['n']}|{c['hit']}/{c['miss']}/{c['out']}|{estimate:.4f}|")
    text+=["","## 冻结初稿的检查结果",""]
    for k in ids:
        result=m["checks"][k]["local"]
        text.append(f"- {k[-3:]}：`{json.dumps(result, ensure_ascii=False)}`")
    text+=["","## 如何复核","",
           "使用 Linux 运行 officeval_constraint_repair.py 加一个全新输出目录；对 B/T/S/I 各用 Windows 官方环境运行 officeval_score_lab.py，再用 officeval_constraint_record.py 核对哈希并生成本表。每项实验均保留 method/、manifest.json、各方法的 repair.json、每次 proposal 及 grader/ 回执。","",
           "冻结模型："+m["model"]+"；OfficeVal 数据修订："+m["dataset_revision"]+"。估价沿用实验统一折算（每百万命中/未命中/输出为 0.15/4.5/13.5 元），不含既有草稿和开发适配器的人工，不是实际账单。加权分不是节省的人工时间。三道开发题特意挑选，不代表总体；已通过的原件留在面板，不算修复成功。"]
    with output.open("x",encoding="utf8") as f:
        f.write("\n".join(text)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    main(args.root,args.output)
