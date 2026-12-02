"""Audit the public split endpoint on two real cut points of one complete meeting."""
import argparse
import hashlib
import json
from pathlib import Path

URL = "https://www.w3.org/2023/03/16-i18n-minutes.html"
SHA = "f9d50f341a17075d3e6907bd281c6c69beda7354d91ba560ede7f31817ce3f40"
ORIGINAL = ("x172","x173","x174","x175","x176","x177")
TARGETS = {"new_style_guide": ["a01", "x160"], "new_owner_1245": ["x043"],
           "1250_earlier_progress": ["x054"], "1250_closure": ["x176", "x177"],
           "1252_earlier_filing": ["x056"], "1252_closure": ["x174", "x175"],
           "1254_closure": ["x172", "x173"]}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, data):
    with path.open("x",encoding="utf8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)


def fetch():
    import httpx
    from lxml import html
    raw=httpx.get(URL, timeout=25).raise_for_status().content
    if sha(raw)!=SHA:
        raise ValueError("Original minutes changed; do not silently rebaseline")
    doc=html.fromstring(raw)
    rows=[{"id":e.get("id"),"line":" ".join(e.text_content().split())}
          for e in doc.xpath('//main[@id="meeting"]/section/*')]
    if len(rows)!=108 or [r["id"] for r in rows[-6:]]!=list(ORIGINAL):
        raise ValueError("Missing meeting body or closure")
    assert doc.xpath('//*[@id="ActionSummary"]//a[@href="#a01"]')
    return rows


def receipt(q, rows):
    matches=[r["id"] for r in rows if q and q in r["line"]]
    return dict(chars=len(q), sha256=sha(q.encode()), positions=matches)


def attempt(client, rows, mode, condition):
    text="\n".join(r["line"] for r in rows)
    resp=client.post("/v1/harness/minutes/split",json=dict(minutes=text,simulated=mode=="rules"))
    data=dict(requested=mode,condition=condition,chars=len(text),input_sha256=sha(text.encode()),http=resp.status_code)
    if resp.is_success:
        obj=resp.json()
        data.update(method=obj["method"], human=[[receipt(q,rows) for q in note["quotes"]]
                      for note in obj["human_followups"]], candidates=[dict(kind=c["candidate_kind"],
                      title=c["title"], anchor=receipt(c["source_quote"],rows)) for c in obj["todos"]])
        return data,obj
    return data,None


def positions(data):
    if "human" not in data:
        return None
    # Only unique, contained quotes hit a source paragraph. This is not a semantic entailment score.
    hits={}
    for name, targets in TARGETS.items():
        group_hits=[i for i,group in enumerate(data["human"],1)
                    if any(len(q["positions"])==1 and q["positions"][0] in targets for q in group)]
        cand_hits=[i for i,c in enumerate(data["candidates"],1)
                   if len(c["anchor"]["positions"])==1 and c["anchor"]["positions"][0] in targets]
        hits[name]=dict(human=group_hits,candidates=cand_hits)
    return hits


def run(source, out):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from services.api.app.api.minutes_routes import router
    from services.api.app.config import get_settings
    from services.api.app.application.minutes_splitter import MAX_MINUTES_CHARS
    src=json.loads(source.read_bytes())
    rows=src["rows"]
    if src["source_sha256"]!=SHA or sha("\n".join(r["line"] for r in rows).encode())!=src["input_sha256"]:
        raise ValueError("Source projection mismatch")
    if len(rows)!=108 or tuple(r["id"] for r in rows[-6:])!=ORIGINAL:
        raise ValueError("Source projection missing required paragraphs")
    if not get_settings().llm_api_key or len("\n".join(r["line"] for r in rows))>MAX_MINUTES_CHARS:
        raise ValueError("Model unavailable or full meeting outside product contract")
    out.mkdir(parents=True,exist_ok=False)
    freeze=dict(source=URL,source_sha256=SHA,full_input_sha256=src["input_sha256"], model=get_settings().llm_model,
        expected={"a01":"Addison to contact Coralie about the style guide; human only, one commitment",
                  "x043":"Addison takes 1245; human only, not a newly created issue",
                  "1250":"early progress is not a new assignment; closed at final cut",
                  "1252_1254":"closed at final cut; do not ask a person or agent to complete these again"},
        order=[["full","rules"],["before_close","model"],["full","model"],["full","model"],["before_close","model"]])
    write(out/"freeze.json",freeze)
    app=FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        for i,(condition,mode) in enumerate(freeze["order"],1):
            rec,actual=attempt(client,rows if condition=="full" else rows[:-6],mode,condition)
            rec["hits"]=positions(rec)
            write(out/f"receipt-{i}.json",rec)
            if actual is not None:
                write(out/f"response-{i}.json",actual)
            print(i,condition,mode,rec["http"],rec.get("method"),len(rec.get("human",[])),len(rec.get("candidates",[])),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_cache",type=Path)
    p.add_argument("--new-run",type=Path)
    args=p.parse_args()
    if args.new_run:
        run(args.source_cache,args.new_run)
    else:
        rows=fetch()
        write(args.source_cache,dict(rows=rows,source_sha256=SHA,input_sha256=sha("\n".join(r["line"] for r in rows).encode())))
