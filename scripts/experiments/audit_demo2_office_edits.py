"""Audit receipts and export reviewable cell edits; do not publish raw employee records."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from . import demo2_office_edits as study


def render_val(value,unbound=False):
    if value is None: return "旧稿未分别列明" if unbound else "待补依据"
    if value=="": return "原表空白"
    return "、".join(value) if isinstance(value,list) else str(value)


def audit(d):
    read=lambda path:json.loads(path.read_bytes())
    frozen=read(d/"freeze.json")
    hashes,cases=study.inputs()
    assert hashes==frozen["files"]
    assert frozen["script"]==study.digest(Path(study.__file__).read_text(encoding="utf8"))
    totals,details,edits={},{},[]
    for k,c in cases.items():
        assert study.digest(c)==frozen["cases"][k]
        item=read(d/(k+".json"))
        ans,rc=item["answers"],item["receipts"]
        base=[dict(role="system",content=study.PROMPT),dict(role="user",content=json.dumps(study.public(c),ensure_ascii=False))]
        assert study.digest(base)==rc["first"]["input_digest"]
        for arm in study.ARMS:
            m=base[:]
            if arm!="blind":
                m.append(dict(role="assistant" if arm=="continued" else "user",content=json.dumps(ans["first"],ensure_ascii=False)))
            assert study.digest(m+[dict(role="user",content=study.FINAL)])==rc[arm]["input_digest"]
        natural=not c["perturbed"] and not c["withheld"]
        details[k]=dict(natural=natural,perturbed=c["perturbed"],withheld=c["withheld"],routes={})
        draft=ans["first"]
        candidate=study.guard(draft,c)
        for arm,output in dict(ans,guard_first=candidate,table=study.fixed(c)).items():
            used=["first",arm] if arm in ("continued","shared") else (["first"] if arm=="guard_first" else ([] if arm=="table" else [arm]))
            summary=study.score(output,c)
            bits=summary.get("fields",{})
            stats=dict(exact=int(summary["exact"]),invalid=int(not summary["valid"]),correct_fields=sum(v["ok"] for v in bits.values()),
                 **{name:sum(v[name] for v in bits.values()) for name in ("repair","damage","unsafe","unnecessary_hold","wrong_binding")},
                 calls=len(used),tokens=sum(rc[u]["tokens"] for u in used))
            totals.setdefault(arm,Counter()).update(stats)
            details[k]["routes"][arm]=stats
        assert candidate is not None and study.score(candidate,c)["exact"], "not eligible for example export"
        for fld,final in candidate["cells"].items():
            before=c["draft"][fld]
            val=final["value"]
            status="待补依据" if val is None else ("保留" if study.equivalent(val,before) else "已修订")
            edits.append([k, "归档原稿" if natural else "受控回放", fld,render_val(before,True),render_val(draft["cells"][fld]["value"]),
                          render_val(val),status,"、".join(final["refs"]) or "无可用的完整依据"])
    return dict(totals=totals,cases=details,actual_calls=sum(len(read(d/(k+".json"))["receipts"]) for k in cases),
                actual_tokens=sum(r["tokens"] for k in cases for r in read(d/(k+".json"))["receipts"].values())),edits


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("directory","json_output","csv_output"): p.add_argument(k,type=Path)
    a=p.parse_args()
    body,rows=audit(a.directory)
    study.save(a.json_output,body)
    with a.csv_output.open("x",encoding="utf-8-sig",newline="") as stream:
        w=csv.writer(stream)
        w.writerow(["条件编号","材料性质","交接字段","测试输入稿","模型首次修订","来源检查后交接值","处理","依据编号"])
        w.writerows(rows)
    print(json.dumps({k:v for k,v in body.items() if k!="cases"},ensure_ascii=False,indent=2))
