"""Equal-call routes on one previously confirmed public office handoff. No live Task creation."""
import argparse
import asyncio
import json
import re
import unicodedata
from datetime import datetime, timezone
from itertools import permutations
from pathlib import Path

import httpx

from .demo2_equal_calls import ARMS, CRITIQUE, REVISE, run_arm
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

PRIOR = ROOT/"docs/evidence/DEMO2-DEFAULT-PRESET-20261122.json"
FILES = ["forte-48f4a8c4d30d94e7","forte-0523e4b92cdfcece","forte-8691e8a3837debd3"]
FORMAT = ('输出一个可直接交接的 JSON 对象。只用以下三个栏名和字段名：'
    '“行政”含“入职日期”“岗位系列”“特殊备注”“依据”；“招聘”含“必备条件”“依据”；'
    '“财务”含“期初方向”“期初余额”“本期借方”“本期贷方”“期末方向”“期末余额”“依据”。'
    '必备条件为逐条复制的原文字符串数组，可去掉“必要项：”前缀；不要改写条件。'
    '依据为实际引用的行编号字符串数组，不重复。其他字段均为原表字符串，空白返回空字符串。')
READ = '核对分给你的原始资料。简短记录要交回的字段、值及来源行号，以 JSON 返回。'
PREFIX = "必要项："
COMMON = ["期初余额","本期借方","本期贷方","期末余额"]


async def sources():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8048/v1/harness/workspace/files/",
                                 trust_env=False,timeout=20) as c:
        docs=[]
        for f in FILES:
            resp=await c.get(f)
            resp.raise_for_status()
            doc=resp.json()
            if doc["file_ref"]!=f: raise ValueError("unexpected preview")
            docs.append(doc)
    a,j,l=docs
    def row(doc,n):
        x,=[r["values"] for r in doc["rows"] if r["row_number"]==n]
        if len(x)!=len(doc["columns"]): raise ValueError("incomplete row")
        return x
    hr=dict(zip(a["columns"],row(a,14),strict=True))
    if hr["姓名"]!="吴嘉木": raise ValueError("wrong target")
    line=row(l,3)
    if "绵阳长城发展融资担保有限公司" not in line[1] or "其他应收往来" not in line[0]:
        raise ValueError("wrong account")
    return ({"入职时间表":{"A14":{k:hr[k] for k in ["姓名","入职日期","岗位系列","特殊备注"]}},
             "文本评测岗位JD":{f"J{i}":s for i,s in enumerate(j["text"].splitlines(),1) if s.strip()}},
            {"往来明细":{"列名":l["columns"],"F3":line}})


def fixed(left,right):
    a=left["入职时间表"]["A14"]
    j=left["文本评测岗位JD"]
    rows={k:v.removeprefix(PREFIX).strip() for k,v in j.items() if v.startswith(PREFIX)}
    if not rows: raise ValueError("no explicitly labelled requirements")
    t=right["往来明细"]
    heads,vals=t["列名"],t["F3"]
    if len(heads)!=len(vals) or heads.count("方向")!=2 or any(heads.count(k)!=1 for k in COMMON):
        raise ValueError("unrecognized ledger layout")
    data={k:vals[heads.index(k)] for k in COMMON}
    for side in ["期初","期末"]:
        i=heads.index(side+"余额")
        if i==0 or heads[i-1]!="方向": raise ValueError("unscoped direction")
        data[side+"方向"]=vals[i-1]
    return {"行政":{k:a[k] for k in ["入职日期","岗位系列","特殊备注"]}|{"依据":["A14"]},
            "招聘":{"必备条件":list(rows.values()),"依据":list(rows)},
            "财务":data|{"依据":["F3"]}}


def score(out,gold):
    def norm(x):
        return re.sub(r"\s+","",unicodedata.normalize("NFKC",x))
    schema=isinstance(out,dict) and set(out)==set(gold)
    bad,refs=[],[]
    for section,wants in gold.items():
        got=out.get(section) if isinstance(out,dict) else None
        schema=schema and isinstance(got,dict) and set(got)==set(wants)
        for field,y in wants.items():
            x=got.get(field) if isinstance(got,dict) else None
            if field=="依据":
                if not isinstance(x,list) or not all(isinstance(v,str) for v in x) or sorted(x)!=sorted(y):
                    refs.append(section)
            elif field=="必备条件":
                if not isinstance(x,list) or not all(isinstance(v,str) for v in x) or sorted(
                    norm(v).removeprefix("必要项:") for v in x)!=sorted(map(norm,y)):
                    bad.append(section+"."+field)
            elif not isinstance(x,str) or norm(x)!=norm(y):
                bad.append(section+"."+field)
    return dict(usable=bool(schema and not bad and not refs),shape=bool(schema),field_errors=bad,ref_errors=refs)


async def run():
    left,right=await sources()
    q=json.loads(PRIOR.read_bytes())["versions"][1]["inputs"]["qs"][0]
    reference=fixed(left,right)
    # Independent gold, checked in the preceding live-preset audit; never sent in the task.
    calibration=json.loads(Path(__file__).with_name("demo2_field_review_cases.json").read_bytes())["tables"]
    if (any(reference["财务"][k]!=calibration["ledger"]["values"][k] for k in (*COMMON,"期初方向","期末方向"))
        or any(reference["行政"][k]!=calibration["onboard"]["values"][k] for k in ("入职日期","岗位系列","特殊备注"))
        or reference["招聘"]["依据"]!=["J7","J8"] or "或者" not in reference["招聘"]["必备条件"][1]):
        raise ValueError("source disagrees with prior field audit; do not sample")
    cfg=load_env()
    root=ROOT/"outputs/research"/("demo2-preset-routes-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True,exist_ok=False)
    def write(name,obj):
        with (root/name).open("x",encoding="utf8") as f: json.dump(obj,f,ensure_ascii=False,indent=2)
    orders=list(permutations(ARMS))[:5]
    write("freeze.json",dict(instruction=q,left=left,right=right,reference=reference,orders=orders,
        model=cfg["LLM_MODEL"],prompts=[FORMAT,READ,CRITIQUE,REVISE],source=digest(Path(__file__).read_text(encoding="utf8")),
        primary="whole deliverable: schema, unambiguous source fields, exact required job clauses, and source IDs",
        unit="one previously confirmed public preset; five repetitions, not five meetings"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=60,trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as c:
        async def call(msg): return await invoke(c,cfg["LLM_MODEL"],msg)
        for rep,order in enumerate(orders,1):
            for arm in order:
                out,receipts,nested=await run_arm(call,arm,{"待办":q,"交付要求":FORMAT},left,right,
                    final_prompt=FORMAT,reader_prompt=READ)
                for label,answer,rc in [(arm,out,receipts)]+([("direct",*nested)] if nested else []):
                    result=score(answer,reference)
                    write(f"{rep}-{label}.json",dict(rep=rep,arm=label,output=answer,calls=rc,score=result))
                    print(rep,label,result,flush=True)
    print(root,flush=True)


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    asyncio.run(run())
