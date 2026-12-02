"""Distinguish 'no evidence' from failure to consume the preceding user message."""
import asyncio
from datetime import datetime,timezone
import json
import httpx
from .demo2_field_deferral import CACHE, ROOT,SYSTEM,choose,digest,envelope,invoke,load_env,parse,save,view


def pack(messages):
    assert [m["role"] for m in messages]==["system","user","user"]
    return [messages[0],dict(role="user",content=messages[1]["content"]+"\n\n"+messages[2]["content"])]


async def run():
    cfg=load_env()
    out=ROOT/"outputs/research"/("demo2-field-envelope-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    out.mkdir()
    cal,_=choose(json.loads(CACHE.read_bytes())["data"])
    probe={k:dict(question=q,turns={0:q,1:a}) for k,q,a in (
        ("A","What is the final desk code?","The final desk code is KELP-804."),
        ("B","What is the final room code?","The final room code is PLUM-517."))}
    examples=[("controlled",probe)]+[(t,{k:view(v) for k,v in rs.items()}) for t,rs in cal[:3]]
    entries=[]
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=60,trust_env=False,
        headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as http:
        for t,v in examples:
            msgs=[dict(role="system",content=SYSTEM),dict(role="user",content=json.dumps(dict(excerpts=v))),
                  dict(role="user",content="Verify each answer against its exchange. Submit fields A and B.")]
            for fmt in (["split","joined"] if len(entries)%4==0 else ["joined","split"]):
                _,ans,rc=await invoke(http,cfg["LLM_MODEL"],msgs if fmt=="split" else pack(msgs))
                d=envelope(ans,"AB")
                spans={k:parse(d.get(k),v[k]["turns"]) for k in v}
                entries.append(dict(doc=t,format=fmt,spans=spans,receipt=rc,view_digest=digest(v)))
    save(out/"probe.json",dict(model=cfg["LLM_MODEL"],cases=entries))
    print(out)
    for r in entries: print(r["doc"],r["format"],r["spans"])


if __name__=="__main__": asyncio.run(run())
