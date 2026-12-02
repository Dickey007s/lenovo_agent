"""Rebuild the two intake studies; evaluate a post-hoc source-span guard separately."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED,ZipFile
from . import demo2_intake_obligation_graph as graph
from . import demo2_zh_intake_contracts as base


def proof(row):
    """Diagnostic only. No positive text means ask for review, not no work exists."""
    text=row["text"]
    if row["kind"]=="heading" or re.search(r"已(?:完成|补充|整改|对齐)|无需|不需要|不再|不得|建议|是否需要调研",text):return None
    clause=re.split(r"[，,]\s*并(?:实施|增加|修改|补充)",text)[0]
    pattern=r"提供.{0,16}(?:文档|数据|情况)|(?:进行|需要|需|请)(?:调研|对比|核对|确认|明确)|(?:调研|对比).{0,12}(?:区别|差异)"
    m=re.search(pattern,clause)
    return dict(start=m.start(),end=m.end(),text=m[0]) if m else None


def plan_score(plan,g):
    form=base.admitted(plan)
    text=(plan["subject"]+" "+" ".join(plan["checks"])).lower() if form else ""
    concepts=all(any(k in text for k in group) for group in g["groups"])
    materials=form and (g["material"] in plan["materials"] if g["material"] else bool(set(plan["materials"])-{"会议原文"}))
    status=form and plan["status"]=="待补业务资料"
    return dict(concepts=concepts,materials=materials,status=status,passed=concepts and materials and status)


def audit(src,orig,run):
    h=lambda p:sha256(p.read_bytes()).hexdigest()
    read=lambda p:json.loads(p.read_bytes())
    freeze=read(run/"freeze.json"); init=read(orig/"freeze.json")
    if (h(Path(graph.__file__))!=freeze["code_sha"] or h(Path(base.__file__))!=freeze["base_code_sha"]
        or h(orig/"intake.json")!=freeze["original"] or h(src/"minutes.html")!=init["source_sha"]
        or h(Path("services/api/app/application/minutes_splitter.py"))!=init["intake_sha"]):raise ValueError("source/code drift")
    result={"scope":"two meeting bodies; one designed after observing the first intake failure; both from same community",
            "legacy_api_calls":3,"simulated_api_calls":1,"plan_and_extract_receipts":0,"plan_and_extract_tokens":0,"meetings":{}}
    for name,filename,gold,when in (("first","minutes.html",base.GOLD,"现在"),("second","second.html",graph.SECOND,"届时")):
        sub=run/name;path=src/filename
        if h(path)!=freeze["materials"][name]:raise ValueError("meeting drift")
        blocks=graph.sections(path,name);rows=graph.index(blocks);truth=graph.expected(rows,gold,when)
        received=read(sub/"legacy.json")
        if not received["status"]==200:raise ValueError("intake failure")
        old,unbound=graph.locate_legacy(received["data"]["todos"],rows)
        intake={"legacy":dict(score=graph.intake_score(old,truth),unbound=unbound)}
        m=dict(original_method=received["data"]["method"],source_ids=truth,plans={},guard_diagnostic={},
               extra_plans={},proofs={},topic_counts=len(blocks));result["meetings"][name]=m
        for arm in ("flat","grouped"):
            record=read(sub/(arm+".json"));decoded=graph.decode(record["output"],rows)
            if decoded!=record["decoded"]:raise ValueError("decoder drift")
            picked=(decoded or {}).get("accepted",{})
            found={k:v["when"] for k,v in picked.items()}
            intake[arm]=dict(valid=decoded is not None,score=graph.intake_score(found,truth))
            guard={k:t for k,t in found.items() if proof(rows[k])}
            m["guard_diagnostic"][arm]=graph.intake_score(guard,truth)
            for k in found:m["proofs"][k]=proof(rows[k])
        if intake!=read(sub/"intake-scores.json"):raise ValueError("intake score drift")
        m["intake"]=intake
        for arm in ("local","context"):
            counts=Counter();detail={}
            for k,v in picked.items(): # 'picked' is the grouped arm used to generate plans.
                rec=read(sub/f"{k}-{arm}.json");plan=rec["plan"]
                if k not in truth:
                    m["extra_plans"][arm]=dict(row=k,classified_non_readonly=base.admitted(plan) and plan["status"]=="非只读交付")
                    continue
                outcome=plan_score(plan,gold[rows[k]["topic"]])
                if v["when"]!=truth[k]:outcome["passed"]=False
                counts.update({s:int(b) for s,b in outcome.items()});detail[k]=outcome
                if name=="first":
                    assert base.grade(plan,rows[k]["topic"])["pass"]==outcome["passed"]
            m["plans"][arm]=dict(counts=counts,detail=detail,denominator=len(truth))
        for f in sub.glob("*.json"):
            receipt=read(f).get("receipt")
            if receipt:
                result["plan_and_extract_receipts"]+=1;result["plan_and_extract_tokens"]+=receipt["tokens"]
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("src","original","run","out","archive"):p.add_argument(key,type=Path)
    a=p.parse_args();r=audit(a.src,a.original,a.run);base.save(a.out,r)
    with ZipFile(a.archive,"x",compression=ZIP_DEFLATED) as z:
        for root,name in ((a.original,"intake"),(a.run,"graph")):
            for path in sorted(root.rglob("*.json")):z.write(path,name+"/"+path.relative_to(root).as_posix())
        for f in (Path(base.__file__),Path(graph.__file__),Path(__file__),a.out):z.write(f,f.name)
