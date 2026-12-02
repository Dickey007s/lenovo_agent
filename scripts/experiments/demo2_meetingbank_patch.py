"""Exploratory intervention: add one missing source block instead of buying full context."""
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import httpx
from . import demo2_meetingbank_review as core


def patch(c):
    need=set(c["off_window"])
    if not need: return None
    q=set(core.words(" ".join(c["draft"].values())))
    def gain(i):
        v=c["blocks"][i]
        return (len(need&core.numbers(v)),len(q&set(core.words(v))),-i)
    candidates=[i for i in range(len(c["blocks"])) if i not in c["focus"]]
    if not candidates: return None
    k=max(candidates,key=gain)
    return k if gain(k)[0] else None


async def run(prior):
    hashes,cases=await core.inputs(core.ROOT/"outputs/research/meetingbank-public-sources")
    f=json.loads((prior/"freeze.json").read_bytes())
    assert hashes==f["hashes"] and [c["key"] for c in cases]==[c["key"] for c in f["cases"]]
    cfg=core.load_env()
    assert cfg["LLM_MODEL"]==f["model"]
    targets=[(c,patch(c)) for c in cases if patch(c) is not None]
    directory=core.ROOT/"outputs/research"/("demo2-meetingbank-patch-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir()
    core.save(directory/"freeze.json",dict(parent=core.digest(f),script=core.digest(Path(__file__).read_text(encoding="utf8")),
        targets={c["key"]:k for c,k in targets},model=cfg["LLM_MODEL"],rule="One block maximizing missing numeric literal coverage, then query overlap, then first in source; experiment after cohort inspection; not an independent holdout. No labels used in selection."))
    print(directory,flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=60,trust_env=False,
             headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for j,(c,k) in enumerate(targets):
            prior_row=json.loads((prior/(c["key"]+".json")).read_bytes())
            initial=prior_row["answers"]["initial"]
            row={}
            for arm in (["keep","fresh"] if j%2==0 else ["fresh","keep"]):
                if arm=="keep" and initial is None: continue
                m=core.frames(c)
                if arm=="keep": m.append(dict(role="assistant",content=json.dumps({"labels":initial})))
                packet={"additional_blocks":{str(k):c["blocks"][k]},"complete":False}
                m.append(dict(role="user",content=json.dumps(packet)+"\nMake a final review of the draft. Use the block IDs for chronological order. "+core.FORMAT))
                _,v,rc=await core.invoke(client,cfg["LLM_MODEL"],m)
                row[arm]=dict(answer=core.labels(v,c["draft"]),receipt=rc)
            core.save(directory/(c["key"]+".json"),row)


if __name__=="__main__": asyncio.run(run(Path(sys.argv[1])))
