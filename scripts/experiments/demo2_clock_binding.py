"""Second-stage diagnostic: factor extraction from the decision, keep the two clocks typed."""
import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

import httpx

from .demo2_clock_review import ZIP, clock_proof, grade, inputs, msg, write
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env


EVIDENCE = ('对 A-D 每栏提取它对应的时间观测，不评判稿件。每个对象含 end、met、ref、quote。'
            'end 枚举 whole（单次完整办理结束）、decision（仅出判定）、unmeasured、unknown；'
            'met 为布尔值，指原表是否明确报告该场景单次办理满足完成时间指标；ref 是来源编号，'
            'quote 是来源中的一段逐字引文，含时长或未测事实。只返回 A-D 键。')
CLAIMS = ('对 A-D 每行提取 note 中明确断言“办理在规定时限内完成”的最小完整子句，'
          '原样返回，不含逗号句号；不判断断言真假。只是报告时间、没有测量、或只说系统耗时，不是达标断言。'
          '返回 A-D 键，每键为原文子句或 null。')
JOINT = '在同一 JSON 输出 evidence、claims 两个对象。evidence 任务：'+EVIDENCE+' claims 任务：'+CLAIMS
KEYS = set("ABCD")


def combine(evidence, claims, rows, sources):
    if not all(isinstance(v,dict) and set(v)==KEYS for v in (evidence,claims)):
        return None
    drop={}
    for k,c in claims.items():
        e=evidence[k]
        if not isinstance(e,dict) or set(e)!={"end","met","ref","quote"} or type(e["met"]) is not bool:
            return None
        if not isinstance(e["end"],str) or e["end"] not in ("whole","decision","unmeasured","unknown"):
            return None
        if not isinstance(e["ref"],str) or e["ref"] not in sources or not isinstance(e["quote"],str) or not e["quote"].strip() or e["quote"] not in sources[e["ref"]]:
            return None
        if c is not None and (not isinstance(c,str) or not c.strip() or rows[k]["note"].count(c)!=1):
            return None
        if c and e["end"]=="unknown":
            return None  # cannot safely bind; route abstains rather than approving or deleting.
        supported = e["end"]=="whole" and e["met"]
        drop[k]=[c] if c and not supported else []
    return {"drop":drop}


async def run(folder):
    source,drafts=inputs()
    cfg=load_env()
    folder.mkdir(exist_ok=False,parents=True)
    write(folder/"freeze.json",dict(at=datetime.now(timezone.utc).isoformat(),model=cfg["LLM_MODEL"],
          archive_sha256=sha256(ZIP.read_bytes()).hexdigest(),policy_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
          prompts=dict(joint=JOINT,evidence=EVIDENCE,claims=CLAIMS),
          level="post-hoc mechanism check after the plain review; same actual drafts, not a new holdout",
          proof=clock_proof(),arms=["joint","shared","separated"],
          rules="invalid output, quote or patch is not a correct abstention; no retries; whole-note retention separately from minimal edits"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]},trust_env=False) as client:
        async def call(prompt, data):
            _,j,r=await invoke(client,cfg["LLM_MODEL"],[msg("system",prompt),msg("user",data)])
            return dict(result=j,receipt=r)
        for i,d in enumerate(drafts):
            rows=d["rows"]
            fields={k:r["field"] for k,r in rows.items()}
            notes={k:r["note"] for k,r in rows.items()}
            full=dict(fields=fields,notes=notes,sources=source)
            jobs={"joint":(JOINT,full),"shared_e":(EVIDENCE,full),"shared_c":(CLAIMS,full),
                  "separated_e":(EVIDENCE,dict(fields=fields,sources=source)),
                  "separated_c":(CLAIMS,dict(fields=fields,notes=notes))}
            calls={}
            keys=list(jobs)[i:]+list(jobs)[:i]
            for k in keys:
                calls[k]=await call(*jobs[k])
            joint=calls["joint"]["result"]
            joint=joint if isinstance(joint,dict) and set(joint)=={"evidence","claims"} else {}
            parts={"joint":(joint.get("evidence"),joint.get("claims"))}
            parts.update({k:(calls[k+"_e"]["result"],calls[k+"_c"]["result"]) for k in ("shared","separated")})
            edits={k:combine(e,c,rows,source) for k,(e,c) in parts.items()}
            scores={k:grade(v,d) for k,v in edits.items()}
            write(folder/f"draft-{i+1}.json",dict(calls=calls,edits=edits,grades=scores))
            print(i+1,{k:v["passed"] for k,v in scores.items()},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_folder",type=Path)
    asyncio.run(run(p.parse_args().new_folder))
