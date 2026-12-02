"""Prospective, two-meeting test of task-only vs task-and-graph routing inputs."""
import argparse
import asyncio
from graphlib import TopologicalSorter
import json
from pathlib import Path

import httpx

from . import demo2_equal_calls as base
from . import demo2_legacy_score_replay as replay
from . import demo2_delegation_router_pilot as old
from .demo2_review_quality import invoke
from .replay_demo2_manifest_v2 import ROOT, digest

CASES = Path(__file__).with_suffix(".json")
PROTOCOL = ROOT/"docs/research/DEMO2-PUBLIC-AGENDA-TRANSFER-PROTOCOL-20261122.md"
FINAL = ('输出 JSON：{"items":{"字段名":{"value":"选项原文","refs":["S1"]}}}。'
         '每一项区分讨论与会议决定，标出支持该字段的来源编号，不引无关项。')
READ = "只读分配给你的议题记录。返回 JSON 笔记，区分提案、讨论、决定；保留来源编号，不补猜其他组的材料。"
VIEWS = ("text", "graph")


def structure(case):
    groups = case["groups"]
    units = case["units"]
    ids = {u["id"] for u in units}
    if not units or len(ids) != len(units) or len(groups) != 2:
        raise ValueError("unexpected work structure")
    used = set()
    deps = {}
    for u in units:
        if not set(u["needs"]) <= ids or not u["groups"] or not set(u["groups"]) <= groups.keys():
            raise ValueError("unknown dependency or source group")
        deps[u["id"]] = u["needs"]
        used.update(u["groups"])
    list(TopologicalSorter(deps).static_order())
    refs = [ref for g in groups.values() for ref in g]
    if used != set(groups) or any(not g for g in groups.values()) or len(refs) != len(set(refs)):
        raise ValueError("invalid source bindings")
    return {"work_units":units, "source_groups":{key:list(g) for key,g in groups.items()}}


def messages(i, case, view):
    if view not in VIEWS:
        raise ValueError(view)
    data = {"case_id":f"T{i:02}", "task":case["task"]}
    if view == "graph":
        data.update(structure(case))
    return [{"role":"system","content":old.SYSTEM}, {"role":"user","content":json.dumps(data,ensure_ascii=False)}]


async def predict(client, model, msg):
    receipt = {"input_digest":digest(msg), "tokens":None}
    try:
        response = await client.post("chat/completions",json=dict(model=model,messages=msg,temperature=0,
            max_tokens=600,response_format={"type":"json_object"},thinking={"type":"disabled"}))
        response.raise_for_status()
        body=response.json()
        receipt["tokens"]=(body.get("usage") or {}).get("total_tokens")
        choice=body["choices"][0]
        if choice.get("finish_reason")!="stop":
            raise ValueError("response not complete")
        facts=replay.validate(old._parse(choice["message"]["content"]))
        receipt.update(facts=facts,score=old._score(facts))
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        receipt["error"]=type(exc).__name__
    return receipt


def assess(case, output):
    refs={r:r for g in case["groups"].values() for r in g}
    grade=base.assess(output,case,case["gold"],refs)
    # The experiment's envelope, not just the items dictionary, must be importable.
    if not isinstance(output,dict) or set(output)!={"items"}:
        grade.update(schema=False,deliverable=False)
    return grade


def summarize(cases, predictions, drafts):
    pairs={}
    for c in cases:
        k=c["id"]
        pairs[k,1]={a:assess(c,drafts[k][a]["output"])["deliverable"] for a in base.ARMS}
    reports={}
    for v in VIEWS:
        scores={}
        for i,c in enumerate(cases,1):
            p=predictions[c["id"]][v]
            if p["input_digest"]!=digest(messages(i,c,v)) or ("score" in p)==("error" in p):
                raise ValueError("prediction mismatch")
            if "score" in p and old._score(replay.validate(p["facts"]))!=p["score"]:
                raise ValueError("score mismatch")
            scores[c["id"]]=p.get("score")
        reports[v]=replay.compare(scores,pairs)
    return reports


async def run(directory):
    cases=replay.read(CASES)["cases"]
    for c in cases:
        structure(c)
    cfg=old._load_env()
    historic=replay.read(ROOT/"outputs/research/demo2-delegation-router-pilot-20261116.json")
    if cfg.get("LLM_MODEL")!=historic["model"] or not cfg.get("LLM_API_KEY") or not cfg.get("LLM_BASE_URL"):
        raise ValueError("missing matching pilot configuration")
    directory.mkdir(parents=True,exist_ok=False)
    replay.write(directory/"freeze.json",dict(cases=cases,model=cfg["LLM_MODEL"],protocol=digest(PROTOCOL.read_text(encoding="utf-8")),
        runner=digest(Path(__file__).read_text(encoding="utf-8")), prompts=digest([old.SYSTEM,READ,FINAL,base.CRITIQUE,base.REVISE])))
    pred,drafts={},{}
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for i,c in enumerate(cases,1):
            k=c["id"]
            pred[k]={}
            for v in (VIEWS if i%2 else reversed(VIEWS)):
                pred[k][v]=await predict(client,cfg["LLM_MODEL"],messages(i,c,v))
                replay.write(directory/f"{k}-{v}.json",pred[k][v])
        async def call(msg):
            return await invoke(client,cfg["LLM_MODEL"],msg)
        for i,c in enumerate(cases):
            k=c["id"]
            drafts[k]={}
            for a in base.ARMS[i:]+base.ARMS[:i]:
                out, calls, _=await base.run_arm(call,a,{"task":c["task"],"fields":c["fields"]},
                    *c["groups"].values(),reader_prompt=READ,final_prompt=FINAL)
                # Keep only the specified public field data; do not save extra model text.
                valid_envelope=isinstance(out,dict) and set(out)=={"items"}
                public={"items":out["items"]} if valid_envelope and isinstance(out["items"],dict) else None
                if public is not None:
                    public={"items":{f:{t:z for t,z in d.items() if t in {"value","refs"}} for f,d in public["items"].items()
                                      if f in c["fields"] and isinstance(d,dict)}}
                if assess(c,out)!=assess(c,public):
                    # Preserve rejection, never repair the submitted answer by projecting it.
                    public=None
                cell={"output":public,"calls":calls,"score":assess(c,public)}
                drafts[k][a]=cell
                replay.write(directory/f"{k}-{a}.json",cell)
    replay.write(directory/"summary.json",summarize(cases,pred,drafts))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_directory",type=Path)
    asyncio.run(run(p.parse_args().new_directory))
