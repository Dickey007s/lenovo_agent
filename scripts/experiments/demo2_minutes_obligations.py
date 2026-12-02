"""Compare the value of the evidence contract and the value of a second reader."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

import httpx
from lxml import html

from .demo2_notice_transfer import invoke, load_env, messages, save

SPEC=Path(__file__).with_suffix(".json")
UNKNOWN="材料不足"
VARIANTS=("完整","缺讨论回复","缺正式决议")
PROMPT="""为办公室交会议交接单，仅就所给片段作答。输出 JSON，顶层仅含本次所问栏目名。
每栏为 {"值":"照抄一个选项或材料不足","据":["段号"]}。只拿直接支持该结论的必要段落，最多三条。
若不能从材料证明，应在这一栏填材料不足且据为空；请保留能判断的另一栏。
出席者意见、提案、投票和正式决议不可互相替代。引用双方问答时，代词不是独立证据。"""


def packet(spec, folder, variant):
    raw=(folder/(spec["day"]+".html")).read_bytes()
    root=html.fromstring(raw.decode("utf-8"))
    rows={}
    mask={"完整":[],"缺讨论回复":spec["drop"]["讨论"],"缺正式决议":spec["drop"]["决议"]}[variant]
    for key in spec["ids"].split():
        entries=root.xpath("//p[@id=$key]",key=key)
        if len(entries)!=1: raise ValueError((spec["day"],key))
        p=entries[0]
        if key not in mask:
            cite=p.find("cite")
            rows[key]=dict(text=" ".join(p.text_content().split()),speaker=cite.text_content().strip().strip("<>:") if cite is not None else "",
                formal="resolution" in p.get("class","").split())
    return rows


def candidates(contract,rows):
    return [{k for k,r in rows.items() if (r["speaker"].casefold()==need["speaker"].casefold()
             if "speaker" in need else r["formal"] and need["formal"].casefold() in r["text"].casefold())}
            for need in contract["needs"]]


def formed(c,contract,rows):
    return (isinstance(c,dict) and set(c)=={"值","据"} and c["值"] in [*contract["answers"],UNKNOWN]
        and isinstance(c["据"],list) and len(c["据"])<=3 and all(isinstance(i,str) and i in rows for i in c["据"])
        and len(set(c["据"]))==len(c["据"]) and (c["值"]==UNKNOWN)==(not c["据"]))


def residual(fields,rows,draft):
    # Observable necessary conditions, not an entailment test. Never sees gold or the variant name.
    work={}; revisit=[]
    for f,contract in fields.items():
        options=candidates(contract,rows)
        c=draft.get(f) if isinstance(draft,dict) else None
        if not all(options):
            work[f]={"值":UNKNOWN,"据":[]}
        else:
            work[f]=c
            if not formed(c,contract,rows) or c["值"]==UNKNOWN or not all(ids.intersection(c["据"]) for ids in options):
                revisit.append(f)
    return work,revisit


def score(spec,rows,out):
    fields=spec["fields"]
    checks={}
    for f,(index,alternatives) in spec["truth"].items():
        possible=[set(a) for a in alternatives if set(a)<=rows.keys()]
        expected=fields[f]["answers"][index] if possible else UNKNOWN
        c=out.get(f) if isinstance(out,dict) else None
        ok=formed(c,fields[f],rows)
        val=c.get("值") if isinstance(c,dict) else None
        cover=ok and (any(a<=set(c["据"]) for a in possible) if possible else c["据"]==[])
        checks[f]=dict(value=val==expected,support=bool(cover),form=ok,
            unsupported=not possible and val in fields[f]["answers"],false_stop=bool(possible) and val==UNKNOWN)
    return dict(whole=isinstance(out,dict) and set(out)==set(fields)
                    and all(c["value"] and c["support"] and c["form"] for c in checks.values()),checks=checks)


def public(fields,rows,keys):
    return {"核对项":{k:dict(问题=fields[k]["ask"],选项=fields[k]["answers"]+[UNKNOWN]) for k in keys},
            "同一份会议摘录":{k:r["text"] for k,r in rows.items()}}


async def run(folder,dest):
    cfg=load_env(); cases=json.loads(SPEC.read_bytes())
    batches=[(s,v,packet(s,folder,v)) for s in cases for v in VARIANTS]
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/"freeze.json",dict(model=cfg["LLM_MODEL"],spec_sha=sha256(SPEC.read_bytes()).hexdigest(),
        code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),purpose="one handoff and two controlled knockouts per meeting",
        pages={s["day"]:sha256((folder/(s["day"]+".html")).read_bytes()).hexdigest() for s in cases},
        endpoints=["complete handoff with covered evidence sets","unsupported definite answer","unnecessary refusal","usage"],
        eligible="one model, same packet, no runtime product data, no retries; failure retained",
        variants=list(VARIANTS),policy="replace structurally impossible field with unknown; review only unsupported or abstained feasible cells",
        sharing="shared initial draft. Full and targeted second readers get exactly same packet; only self sees first answer"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]},timeout=65,trust_env=False) as client:
        for i,(s,v,rows) in enumerate(batches):
            fields=s["fields"];keys=list(fields);receipt={};outs={};paths={}
            sub=dest/f'{s["day"]}-{VARIANTS.index(v)}';sub.mkdir()
            async def call(name,asked,history=None,see=False,review=True):
                data=public(fields,rows,asked)
                if review: data["要求"]="核对原始记录，再提交所问栏目。"
                if see:data["上一份判断"]=history
                _,o,r=await invoke(client,cfg["LLM_MODEL"],messages(PROMPT,data))
                receipt[name]=r
                save(sub/(name+".json"),dict(output=o,receipt=r))
                return o
            first=await call("first",keys,review=False)
            work,targets=residual(fields,rows,first)
            outs["direct"]=first;outs["rule_only"]=work;paths["direct"]=paths["rule_only"]=["first"]
            for style in (("self","blind") if i%2==0 else ("blind","self")):
                full=await call(style,keys,first,style=="self")
                outs[style]=full;paths[style]=["first",style]
                name="target_"+style
                if not targets:
                    outs[name]=work;paths[name]=["first"]
                else:
                    suffix=style if targets==keys else name
                    patch=full if targets==keys else await call(name,targets,first,style=="self")
                    outs[name]={**work,**{f:patch.get(f) if isinstance(patch,dict) and set(patch)==set(targets) else None for f in targets}}
                    paths[name]=["first",suffix]
            save(sub/"result.json",dict(rows=list(rows),targets=targets,outputs=outs,paths=paths,
                scores={a:score(s,rows,o) for a,o in outs.items()}))
            print(sub.name,targets,{a:score(s,rows,o)["whole"] for a,o in outs.items()},flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("dest",type=Path)
    args=p.parse_args();asyncio.run(run(args.source,args.dest))
