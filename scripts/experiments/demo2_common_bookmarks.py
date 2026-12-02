"""Fresh meeting IDs: does retaining agreed evidence beat either reader alone?"""
import asyncio
from datetime import datetime, timezone
from itertools import combinations
import json
from pathlib import Path

import httpx

from .demo2_disputed_bookmarks import ASK, DOCS, REV, ROOT, candidates, digest, invoke, load_env, measure, parse, save

HOLDOUT="Bed016 Bmr023 Bro027 ES2004d ES2011d IS1003a TS3004b TS3011a education_4 education_9".split()
CHECK="Check for a distinct relevant exchange or a merely topical bookmark. Make your own selection."


def merge(a,b,fallback):
    if a is None or b is None:
        return None
    overlap=sorted(set(a)&set(b))
    return overlap if overlap else fallback


async def run():
    assert not set(DOCS)&set(HOLDOUT)
    cfg=load_env()
    out=ROOT/"outputs/research"/("demo2-common-bookmarks-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    out.mkdir()
    cache=ROOT/"outputs/research/qmsum-sources"/REV
    cache.mkdir(parents=True,exist_ok=True)
    batch=[]
    async with httpx.AsyncClient(follow_redirects=True,timeout=50) as http:
        for d in HOLDOUT:
            p=cache/(d+".json")
            if not p.exists():
                r=await http.get(f"https://raw.githubusercontent.com/Yale-LILY/QMSum/{REV}/data/ALL/test/{d}.json")
                r.raise_for_status()
                with p.open("xb") as f: f.write(r.content)
            raw=json.loads(p.read_bytes())
            qs=raw["specific_query_list"]
            j=min(range(len(qs)),key=lambda i:digest(["bookmark-b",d,i]))
            q=qs[j]["query"]
            turns=[t["content"] for t in raw["meeting_transcripts"]]
            ids,_,_=candidates(turns,q)
            cards=[dict(id=i,previous=" ".join(turns[i-1].split()[-28:]) if i else "",
                        center=" ".join(turns[i].split()[:120]),following=" ".join(turns[i+1].split()[:28])
                        if i+1<len(turns) else "") for i in ids]
            base=[dict(role="system",content=ASK),dict(role="user",content=json.dumps(dict(question=q,cards=cards)))]
            batch.append((dict(doc=d,j=j,ids=ids,source=digest(raw),input_digest=digest(base)),base))
    freeze=dict(revision=REV,code=digest(Path(__file__).read_text(encoding="utf8")),
                dependency=digest(Path(__file__).with_name("demo2_disputed_bookmarks.py").read_text(encoding="utf8")),
                meetings=[m for m,_ in batch],model=cfg["LLM_MODEL"],order="blind-first vs initial-first by document hash",
                primary="same range-complete and zero-stray metric as discovery; all cases including invalid; paired by meeting",
                hypothesis="consult only on two initial bookmarks; when both readers share any IDs keep exactly intersection; when disjoint use anonymous union judge. No fallback on invalid. Compare against initial alone, independent reader alone, own revisiting with same fusion, and unrestricted judge. Do not enable if no net gain vs stronger single prompt or if omissions increase.")
    save(out/"freeze.json",freeze)
    print(out,flush=True)
    sem=asyncio.Semaphore(3)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=55,trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as http:
        async def one(m,base):
            async with sem:
                calls={}
                async def ask(key,prompt,allowed):
                    _,v,calls[key]=await invoke(http,cfg["LLM_MODEL"],base+[dict(role="user",content=prompt)])
                    return parse(v,allowed)
                prompts={"single":"Select the bookmarks.","standalone":CHECK}
                order=list(prompts)
                if digest(m["doc"])[0]<"8": order.reverse()
                ans={key:await ask(key,prompts[key],m["ids"]) for key in order}
                paths={k:[k] for k in order}
                a,b=ans["single"],ans["standalone"]
                active=a is not None and len(a)==2
                for mode in ("independent","own"):
                    key="standalone" if mode=="independent" else "own_check"
                    steps=["single"]
                    fallback=None
                    if active:
                        v=b if mode=="independent" else await ask(key,CHECK+" Your first selection: "+json.dumps(a),m["ids"])
                        steps.append(key)
                        if v is not None and a!=v:
                            pool=sorted(set(a)|set(v))
                            jk=mode+"_judge"
                            fallback=await ask(jk,"Resolve a disagreement. The only eligible central IDs are "+
                                json.dumps(pool)+". Choose against the supplied meeting evidence, not number of votes.",pool)
                            ans[mode+"_free"]=fallback
                            paths[mode+"_free"]=steps+[jk]
                            if not set(a)&set(v): steps.append(jk)
                        else:
                            ans[mode+"_free"]=v
                            paths[mode+"_free"]=steps[:]
                        ans[mode]=merge(a,v,fallback)
                    else:
                        ans[mode]=ans[mode+"_free"]=a
                        paths[mode+"_free"]=steps[:]
                    paths[mode]=steps
                save(out/(m["doc"]+".json"),dict(answers=ans,paths=paths,calls=calls,active=active))
                print(m["doc"],active,flush=True)
        await asyncio.gather(*(one(*case) for case in batch))
    rows=[]
    for m,_ in batch:
        q=json.loads((cache/(m["doc"]+".json")).read_bytes())["specific_query_list"][m["j"]]
        ranges=[(int(l),int(h)) for l,h in q["relevant_text_span"]]
        assert ranges and all(0<=l<=h for l,h in ranges)
        row=json.loads((out/(m["doc"]+".json")).read_bytes())
        ceiling=any(measure(x,ranges)["pass"] for k in (1,2) for x in combinations(m["ids"],k))
        rows.append(dict(**m,**row,ranges=ranges,ceiling=ceiling,score={k:measure(v,ranges) for k,v in row["answers"].items()}))
    save(out/"results.json",dict(freeze=freeze,rows=rows))


if __name__=="__main__":
    asyncio.run(run())
