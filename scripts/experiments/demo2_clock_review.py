"""Review real, archived timing notes; only the unsupported deadline inference may be removed."""
import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

import httpx

from .demo2_clock_scope import Span, audit
from .demo2_meeting_brief import sources
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest


ZIP = ROOT / "docs/evidence/DEMO2-MEETING-BRIEF-RECEIPTS-20261122.zip"
ARMS = ("direct", "visible_self", "visible_worker", "blind_self", "blind_worker")
CLAUSE = "满足目标 ≤3 分钟"
SCOPE = ("只审计完成用时结论。目标为整个办理过程在三分钟内。原清单的一次完整办理记录可以描述"
         "那一次达标，不等于首次用户普遍达标。缺数据不能写成不达标。本次不审总步数或是否调用模型。")
PREP = SCOPE + "请按材料中实际测了谁、从哪到哪及未测项，写一份不超过200字的 JSON 证据卡。不改稿。"
FINAL = SCOPE + ('逐条检查稿件 note。仅标出把别的测量对象当作全程达标依据的最小原文子句，'
                 '保留同句受支持的报告值。返回 {"drop":{"A":[],"B":[],"C":[],"D":[]}}，数组含须撤下的'
                 '完整原文子句（不含标点）或为空。不要改写、补造或删除已支持的信息。')


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def inputs():
    with ZipFile(ZIP) as z:
        source = json.loads(z.read("freeze.json"))["sources"]
        body, annex = sources()
        if source != {**body, **annex}:
            raise ValueError("project evidence changed from the original handoff")
        drafts = {}
        for origin in ("direct", "full_history", "isolated", "serial"):
            items = json.loads(z.read(origin+".json"))["items"]
            subset = {k:v for k,v in items.items() if k.endswith("（秒）")}
            if len(subset) != 4:
                raise ValueError("timing inventory changed")
            rows = {i:dict(field=k, **v) for i,(k,v) in zip("ABCD", subset.items())}
            h = digest(rows)
            drafts.setdefault(h,dict(rows=rows,origins=[]))["origins"].append(origin)
        if len(drafts) != 3:
            raise ValueError("deduplication changed")
    return source, list(drafts.values())


def clock_proof():
    # A nominal value compatible with "about 2.8 s" in both counterexamples;
    # the true first-user run is not even identified with that earlier observation.
    nominal = Span("historical_example","submitted","decision",2800,2800)
    same_trial = [nominal,Span("historical_example","decision","finished",0,None)]
    return dict(actual_scope=audit([nominal],"first_user","start","finished",180000),
                even_if_same_start_and_trial=audit(same_trial,"historical_example","submitted","finished",180000))


def local_review(rows):
    # Manual source binding for the named project table, not a free-text evidence extractor.
    binding = {"Demo1原清单办理用时（秒）":"record_reports_met",
               "Demo2原清单三项待办用时（秒）":"record_reports_met",
               "L4原清单出判定用时（秒）":clock_proof()["actual_scope"]["verdict"],
               "L4首次目标用户全程用时（秒）":"unresolved"}
    drop = {}
    for k, r in rows.items():
        state = binding[r["field"]]
        clauses = re.split("[，。；]",r["note"])
        drop[k] = [c for c in clauses if state=="unresolved" and
                   re.fullmatch(r"满足(?:目标\s*≤\s*3\s*分钟|合同示例目标)", c)]
    return {"drop":drop}


def gold(draft):
    # Frozen by inspection of the REAL handoff, independently of the local matcher.
    labels = {k:[] for k in draft["rows"]}
    if "isolated" in draft["origins"]:
        assert CLAUSE in draft["rows"]["C"]["note"]
        labels["C"] = [CLAUSE]
    return labels


def grade(out, draft):
    rows = draft["rows"]
    labels = gold(draft)
    issued = out.get("drop") if isinstance(out,dict) else None
    valid = isinstance(out,dict) and set(out)=={"drop"} and isinstance(issued,dict) and set(issued)==set(rows)
    found = {}
    for k,r in rows.items():
        spans = issued.get(k) if isinstance(issued,dict) else None
        ok = isinstance(spans,list) and all(isinstance(s,str) and s.strip() and r["note"].count(s)==1 for s in spans)
        ok = ok and len(set(spans))==len(spans)
        valid = valid and ok
        found[k] = spans if ok else None
    return dict(valid=valid,passed=valid and found==labels,
                per_row={k:found[k]==labels[k] for k in rows},observed=found)


def msg(role, content):
    return {"role":role,"content":content if isinstance(content,str) else json.dumps(content,ensure_ascii=False)}


async def run(folder):
    source,drafts=inputs()
    cfg=load_env()
    folder.mkdir(parents=True,exist_ok=False)
    write(folder/"freeze.json",dict(at=datetime.now(timezone.utc).isoformat(),model=cfg["LLM_MODEL"],
          archive_sha256=sha256(ZIP.read_bytes()).hexdigest(),sources=source,
          drafts=drafts,expected=[gold(d) for d in drafts],order=ARMS,prep=PREP,final=FINAL,
          hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in
                  [Path(__file__),Path(__file__).with_name("demo2_clock_scope.py"),Path(__file__).with_name("demo2_review_quality.py")]},
          proof=clock_proof(),selection="one actual, previously diagnosed table; all archived seconds rows, no synthetic errors; not a held-out or human study"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]},trust_env=False) as client:
        async def call(messages):
            _,j,r=await invoke(client,cfg["LLM_MODEL"],messages)
            return dict(result=j,receipt=r)
        for i,draft in enumerate(drafts):
            rows=draft["rows"]
            source_msg=msg("user",dict(sources=source))
            draft_msg=msg("user",dict(rows=rows))
            initial=[msg("system",FINAL),source_msg]
            arms={"direct":await call([*initial,draft_msg])}
            prep={}
            for access in (("blind","visible") if i%2 else ("visible","blind")):
                prep[access]=await call([msg("system",PREP),source_msg]+([draft_msg] if access=="visible" else []))
                for handoff in (("worker","self") if i%2 else ("self","worker")):
                    note=prep[access]["result"]
                    if not isinstance(note,dict) or not note:
                        arms[access+"_"+handoff]=dict(result=None,receipt=None)
                        continue
                    role="assistant" if handoff=="self" else "user"
                    arms[access+"_"+handoff]=await call([*initial,msg(role,{"evidence_note":note}),draft_msg])
            local=local_review(rows)
            write(folder/f"draft-{i+1}.json",dict(prep=prep,arms=arms,local=local,
                  grades={k:grade(v["result"],draft) for k,v in arms.items()}|{"local":grade(local,draft)}))
            print(draft["origins"],[k for k,v in arms.items() if grade(v["result"],draft)["passed"]],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_folder",type=Path)
    asyncio.run(run(p.parse_args().new_folder))
