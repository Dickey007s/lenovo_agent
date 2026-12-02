"""Check the actual split handler against known records and a different office format."""
import argparse
import asyncio
from hashlib import sha256
from pathlib import Path

from services.api.app.application import minutes_agenda, minutes_splitter
from . import demo2_intake_obligation_graph as graph
from . import demo2_zh_intake_contracts as base


def transfer(path):
    p = base.Paragraphs()
    p.feed(path.read_text(encoding="utf8"))
    body, = [s for s in p.paragraphs if "议题一：为openEuler社区" in s and "2021.04.28" in s]
    start, end = body.index("议题一："), body.index("2021.04.28")+len("2021.04.28")
    text = body[start:end].strip()
    assert "@" not in text and len(text)<6000
    return text


async def run(src, holdout, out):
    app = base.FastAPI()
    app.include_router(base.router)
    cases = {name:"\n".join(graph.sections(src/file,name).values())
             for name,file in [("first","minutes.html"),("second","second.html")]}
    cases["openEuler"] = transfer(holdout)
    out.mkdir(parents=True,exist_ok=False)
    base.save(out/"freeze.json",dict(hashes={n:sha256(s.encode()).hexdigest() for n,s in cases.items()},
        code={m.__name__:sha256(Path(m.__file__).read_bytes()).hexdigest() for m in (minutes_agenda,minutes_splitter)},
        holdout_url="https://mailweb.openeuler.org/archives/list/dev%40openeuler.org/thread/IPUQDZTSGXLBEGA47Z2JELAPJ56RIGST/",
        holdout_file_sha=sha256(holdout.read_bytes()).hexdigest(),model=base.get_settings().llm_model,
        goals={"first":"four existing source obligations now; zero deferred",
               "second":"zero now, two future graduation checks",
               "openEuler":"different community and textual format; one named analysis and recommendation about scl+Developer Toolset. Count it once across candidates and human handoffs. Do not turn implementation, prior decision, or discussion of timing into additional AI work."}))
    async with base.httpx.AsyncClient(transport=base.httpx.ASGITransport(app=app),base_url="http://test") as c:
        for name,s in cases.items():
            for sim in (True,False):
                res=await c.post("/v1/harness/minutes/split",json={"minutes":s,"simulated":sim})
                data=res.json()
                base.save(out/(name+("-rules" if sim else "-provider")+".json"),dict(http=res.status_code,data=data))
                print(name,sim,res.status_code,data.get("method"),len(data.get("todos",[])),
                      len(data.get("deferred_checks",[])),len(data.get("human_followups",[])),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("src","holdout","out"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    asyncio.run(run(a.src,a.holdout,a.out))
