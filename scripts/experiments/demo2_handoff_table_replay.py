"""Replay the full source-bound handoff table and hold out a status-heavy agenda."""
import argparse
import asyncio
from hashlib import sha256
from pathlib import Path

from services.api.app.application import minutes_agenda, minutes_splitter

from . import demo2_intake_obligation_graph as graph
from . import demo2_zh_intake_contracts as base


def body(path, marker):
    parser = base.Paragraphs()
    parser.feed(path.read_text(encoding="utf8"))
    paragraph, = [p for p in parser.paragraphs if marker in p]
    return paragraph[paragraph.index(marker):]


def known(path):
    text = body(path, "议题一：为openEuler社区")
    # Keep both full table rows, including the last owner cell; omit the signature.
    return text.split("Best Regards", 1)[0].strip()


async def run(sources, public, dest):
    cases = {
        "table": known(public/"holdout.html"),
        "new-qa": body(public/"qa-independent.html","本次会议主要内容：").strip(),
        "previous-current": "\n".join(graph.sections(sources/"minutes.html","first").values()),
        "previous-deferred": "\n".join(graph.sections(sources/"second.html","second").values()),
    }
    assert all("@" not in s and len(s)<6000 for s in cases.values())
    app = base.FastAPI()
    app.include_router(base.router)
    dest.mkdir(parents=True,exist_ok=False)
    base.save(dest/"freeze.json",dict(inputs={k:sha256(v.encode()).hexdigest() for k,v in cases.items()},
        code={m.__name__:sha256(Path(m.__file__).read_bytes()).hexdigest() for m in (minutes_agenda,minutes_splitter)},
        expectations={"table":"two human handoffs, one analysis cited twice, zero current",
                      "new-qa":"no current AI work; report unresolved scope if gated, not a successful parse",
                      "previous-current":4,"previous-deferred":2}))
    async with base.httpx.AsyncClient(transport=base.httpx.ASGITransport(app=app),base_url="http://test") as client:
        for name,s in cases.items():
            for simulated in (True,False):
                response = await client.post("/v1/harness/minutes/split",json=dict(minutes=s,simulated=simulated))
                d = response.json()
                base.save(dest/f"{name}-{'simulated' if simulated else 'normal'}.json",
                          dict(status=response.status_code,data=d))
                print(name,simulated,response.status_code,d.get("method"),len(d.get("todos",[])),
                      len(d.get("deferred_checks",[])),len(d.get("human_followups",[])),flush=True)
                if name=="table":
                    assert response.is_success and d["method"]=="rules" and not d["todos"] and not d["deferred_checks"]
                    assert sorted(len(note["quotes"]) for note in d["human_followups"]) == [1,2]
                    for note in d["human_followups"]:
                        assert all(s.count(q)==1 for q in note["quotes"])
                    pair, = [n["quotes"] for n in d["human_followups"] if len(n["quotes"])==2]
                    assert all("Toolset" in q for q in pair) and "2021.04.28" in pair[1]
                elif name=="new-qa":
                    assert not d.get("todos") and response.status_code in {200,422}
                elif name=="previous-current":
                    assert len(d["todos"])==4 and not d["deferred_checks"] and not d["human_followups"]
                else:
                    assert len(d["deferred_checks"])==2 and not d["todos"] and not d["human_followups"]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("sources","public","dest"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    asyncio.run(run(a.sources,a.public,a.dest))
