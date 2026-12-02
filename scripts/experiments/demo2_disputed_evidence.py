"""New documents, locked diagnostic: equal polarity but differing cited evidence is a review flag, not a veto."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile

import httpx

from .demo2_long_document import save
from .demo2_mixed_transfer import PROMPT, route
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env


def choose(data,prior):
    occupied={c["group"] for c in prior["cases"]}
    h=lambda s:sha256(("evidence-divergence-fresh/1:"+s).encode()).hexdigest()
    chosen=[]
    for tag,target in (("unknown",8),("yes",4),("no",4)):
        n=0
        for pid,p in sorted(data.items(),key=lambda kv:h(kv[0])):
            if pid in occupied:
                continue
            text=[p["abstract"],*(t for s in p["full_text"] for t in s["paragraphs"])]
            text=[t for t in text if t and t.strip()]
            if not 3500<=sum(map(len,text))<=23000:
                continue
            for q in sorted(p["qas"],key=lambda q:h(q["question_id"])):
                anns=[x["answer"] for x in q["answers"]]
                if not anns or not re.match(r"^(is|are|was|were|did|do|does|can|could|has|have|will|would)\b",q["question"],re.I):
                    continue
                ok=(all(a["unanswerable"] for a in anns) if tag=="unknown" else
                    all(not a["unanswerable"] and a["yes_no"] is (tag=="yes") and a["evidence"] and
                        all(text.count(t)==1 for t in a["evidence"]) for a in anns))
                if not ok:
                    continue
                chosen.append(dict(group=pid,id=q["question_id"],q=q["question"],gold=tag,
                                   src={f"P{i:03}":t for i,t in enumerate(text)}))
                occupied.add(pid);n+=1
                break
            if n==target:
                break
        if n!=target:
            raise ValueError(f"{tag} eligible: {n} of {target}")
    return sorted(chosen,key=lambda c:h(c["id"]))


def signals(draft,review,src):
    def valid(o):
        return (isinstance(o,dict) and set(o)=={"answer","refs","calc"} and o["calc"] is None and
                o["answer"] in ("yes","no","unknown") and isinstance(o["refs"],list) and
                all(isinstance(k,str) and k in src for k in o["refs"]) and len(o["refs"])==len(set(o["refs"])))
    if not valid(draft) or not valid(review):
        return dict(invalid=True, disputed=False, value_disagreement=False)
    definite=draft["answer"] in ("yes","no")
    return dict(invalid=False,disputed=definite and draft["answer"]==review["answer"]
                and set(draft["refs"])!=set(review["refs"]),
                value_disagreement=definite and draft["answer"]!=review["answer"])


async def run(papers, prior, dest):
    with tarfile.open(papers) as archive:
        # Only one new unknown met the short-doc filter in dev. Switch the *whole* replication
        # to the untouched train partition before any calls; do not selectively fill one stratum.
        data=json.load(archive.extractfile("qasper-train-v0.3.json"))
        dev=json.load(archive.extractfile("qasper-dev-v0.3.json"))
        cases=choose({k:v for k,v in data.items() if k not in dev},json.loads(prior.read_bytes()))
    cfg=load_env();dest.mkdir(parents=True,exist_ok=False)
    save(dest/"freeze.json",dict(cases=[{k:v for k,v in c.items() if k!="src"} for c in cases],
        old_freeze_sha=sha256(prior.read_bytes()).hexdigest(),archive_sha=sha256(papers.read_bytes()).hexdigest(),
        code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),model=cfg["LLM_MODEL"],prompt=PROMPT,
        endpoint="capture of a definite draft on annotated unanswerable; count flags on answerable separately",
        primary="flag only among prospectively nominated delegate cases", secondary="all cases, diagnostic"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=65,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def trial(i,c):
            async def ask(remit,previous):
                msg=dict(task=c["q"],requested="polar",sources=c["src"],remit=remit,previous=previous)
                _,o,rc=await invoke(client,cfg["LLM_MODEL"],[dict(role="system",content=PROMPT),
                          dict(role="user",content=json.dumps(msg,ensure_ascii=False))])
                return o,rc
            initial,rc=await ask("Prepare the handoff.",[])
            choice,reason=route("polar",c["q"],c["src"],initial)
            save(dest/f"{i:02}-choice.json",dict(id=c["id"],draft=initial,choice=choice,reason=reason,call=rc))
            arms=("main","blind") if i%2==0 else ("blind","main")
            for a in arms:
                rev,receipt=await ask("Check the evidence and give your own answer.",[initial] if a=="main" else [])
                save(dest/f"{i:02}-{a}.json",dict(out=rev,call=receipt,signals=signals(initial,rev,c["src"])))
        for i in range(0,len(cases),3):
            await asyncio.gather(*(trial(j,cases[j]) for j in range(i,min(i+3,len(cases)))))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("papers","prior","new_folder"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    asyncio.run(run(a.papers,a.prior,a.new_folder))
