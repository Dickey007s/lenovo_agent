"""Freeze routing on two complete meetings before observing any candidate execution."""
import asyncio
import hashlib
import json
import random
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

import httpx

from .demo2_evidence_graph_policy import Choice, allocate, conservative_gain
from .demo2_equal_calls import CRITIQUE, REVISE
from .demo2_message_credit import READ, ROOT, digest, invoke, load_env, messages, verdict

SPEC = Path(__file__).with_suffix(".json")
PRIOR = ROOT/"docs/evidence/DEMO2-MESSAGE-CREDIT-20261122.json"
CAP = 12000  # per selected task, total reported tokens incl. selection. Eligibility limit, not provider billing limit.
MERGE = ('Return only JSON {"items":{"exact field name":{"value":"exact listed option","refs":["paragraph ID"]}}}. '
         'For each field cite one or two directly supporting paragraph IDs from the meeting. '
         'A note is not a source. A proposal or a speaker name is not an appointment or final decision.')
ROUTER = ('Choose a workflow BEFORE solving this office task. CC: a controller with grouped verbatim evidence; '
          'self: same controller drafts, reviews, revises; serial: two readers share a note then merge; '
          'NN: isolated readers then merge. Optimize first-pass field and citation correctness within the stated budget. '
          'Return only {"graph":"CC|self|serial|NN"}. Do not answer the task.')
GRAPHS = ("CC","self","serial","NN")


class Minutes(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.heading = None
        self.current = None
        self.parts = []
        self.rows = {}
        self.sections = []

    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="main" and a.get("id")=="meeting":
            self.inside=True
        if not self.inside: return
        if tag in ("h2","h3","p"):
            assert self.current is None
            self.heading=tag
            self.current=a.get("id") or ("heading" if tag!="p" else None)
            assert self.current
            self.parts=[]
        if tag=="br": self.parts.append(" ")

    def handle_data(self,s):
        if self.current is not None: self.parts.append(s)

    def handle_endtag(self,tag):
        if self.inside and tag==self.heading:
            value=" ".join("".join(self.parts).split())
            if tag=="p":
                assert self.current not in self.rows and value
                self.rows[self.current]=value
            else:
                self.sections.append((len(self.rows),value))
            self.current=self.heading=None
        if tag=="main": self.inside=False


def pack(parser):
    entries=list(parser.rows.items())
    split=(len(entries)+1)//2
    packets=[]
    for start,end in [(0,split),(split,len(entries))]:
        headings=[(i,h) for i,h in parser.sections if start<=i<end]
        if start and not any(i==start for i,_ in headings):
            active=[h for i,h in parser.sections if i<start]
            if active: headings.insert(0,(start,active[-1]))
        packets.append(dict(headings=[dict(before=entries[i][0],title=h) for i,h in headings],
                            paragraphs=dict(entries[start:end])))
    return packets


def passing(score, receipts, token_cap=CAP):
    n=[r.get("tokens") for r in receipts]
    metered=bool(n) and all(type(t) is int and t>0 for t in n)
    total=sum(n) if metered else None
    within=metered and total<=token_cap and len(n)<=4 and not any(r.get("error") for r in receipts)
    return dict(passed=bool(within and score["passed"]),tokens=total,calls=len(n),within=within)


def prereg(tasks,prior):
    recs=[dict(motif=r["case"],meeting="previous_project_review",pair=r["case"]+str(r["rep"]),
               delivered=dict(NN=r["strict"]["NN"],CC=r["strict"]["CC"],serial=r["strict"]["AB_shared"],self=r["strict"]["self"])) for r in prior["rows"]]
    bounds={t["id"]:conservative_gain(recs,"NN",["CC","serial","self"],motif=t["motif"],simultaneous_tests=6) for t in tasks}
    plans={}
    for meet in {t["meeting"] for t in tasks}:
        items=[t for t in tasks if t["meeting"]==meet]
        # Reserve half the meeting budget for the two simple routes. Each upgrade
        # reserves one extra 6000-token block; actual spends are never policy inputs.
        selected=allocate([[Choice("NN",6000,bounds[t["id"]],True)] if bounds[t["id"]] is not None else [] for t in items],6000*len(items))
        plans.update({t["id"]:("CC" if g=="baseline" else g) for t,g in zip(items,selected["graphs"],strict=True)})
    return plans,bounds


async def run():
    spec=json.loads(SPEC.read_bytes())
    cfg=load_env()
    directory=ROOT/"outputs/research"/("demo2-public-graph-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    directory.mkdir()
    def save(name,body):
        with (directory/name).open("x",encoding="utf8") as f: json.dump(body,f,ensure_ascii=False,indent=2)
    docs,source_meta={},{}
    async with httpx.AsyncClient(timeout=25,follow_redirects=True) as source_client:
        for k,url in spec["meetings"].items():
            rr=await source_client.get(url)
            rr.raise_for_status()
            p=Minutes()
            p.feed(rr.content.decode("utf8"))
            p.close()
            assert not p.inside and p.current is None and len(p.rows)>=30
            docs[k]=pack(p)
            source_meta[k]=dict(url=url,sha256=hashlib.sha256(rr.content).hexdigest(),
                                packets_digest=digest(docs[k]),paragraphs=len(p.rows),headings=p.sections)
    prior=json.loads(PRIOR.read_bytes())
    plans,bounds=prereg(spec["tasks"],prior)
    tasks=spec["tasks"][:]
    random.Random(20261123).shuffle(tasks)
    save("freeze.json",dict(spec=spec,source=source_meta,prior=digest(prior),plans=plans,bounds=bounds,
           model=cfg["LLM_MODEL"],cap=CAP,case_order=[t["id"] for t in tasks],
           case_runner=digest(Path(__file__).read_text(encoding="utf8")),prompts=digest([MERGE,READ,CRITIQUE,REVISE,ROUTER]),
           difficulty={t["id"]:("NN" if len(t["fields"])>1 else "CC") for t in tasks},
           policy_scope="fixed researcher-confirmed tasks, all main-body paragraphs, no automatic minutes extraction; one run per task and graph; no repairs or rerouting; routed outputs paired from chosen graph"))
    print(directory,flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=50,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        decisions={}
        for t in tasks:
            public={k:t[k] for k in ["task","fields"]}
            pp=docs[t["meeting"]]
            _,out,rc=await invoke(client,cfg["LLM_MODEL"],messages(ROUTER,dict(public,packets=len(pp),paragraphs=[len(x["paragraphs"]) for x in pp],max_tokens_total=CAP)))
            graph=out.get("graph") if isinstance(out,dict) else None
            decisions[t["id"]]=dict(graph=graph if graph in GRAPHS else None,receipt=rc)
        save("locked-decisions.json",decisions)
        for t in tasks:
            pp=docs[t["meeting"]]
            sources={k:v for packet in pp for k,v in packet["paragraphs"].items()}
            for _,groups,allowed in t["gold"]:
                assert set(allowed).union(*(s.split("|") for s in groups))<=sources.keys()
            public={k:t[k] for k in ["task","fields"]}
            calls={}
            async def query(key,msg):
                _,out,receipt=await invoke(client,cfg["LLM_MODEL"],msg)
                calls[key]=receipt
                return out
            def merge(notes): return messages(MERGE,dict(public,source_packets=pp,notes=notes))
            base=merge([])
            answers={}
            answers["CC"]=await query("cards",base)
            answers["self"]=None
            if isinstance(answers["CC"],dict):
                history=base+[dict(role="assistant",content=json.dumps(answers["CC"],ensure_ascii=False)),dict(role="user",content=CRITIQUE)]
                critique=await query("review",history)
                if isinstance(critique,dict):
                    answers["self"]=await query("revise",history+[dict(role="assistant",content=json.dumps(critique,ensure_ascii=False)),dict(role="user",content=REVISE)])
            a=await query("a",messages(READ,dict(public,sources=pp[0])))
            order=["NN","serial"] if tasks.index(t)%2==0 else ["serial","NN"]
            for graph in order:
                body=dict(public,sources=pp[1])
                if graph=="serial": body["prior_note"]=a
                b=await query("b_"+graph,messages(READ,body))
                answers[graph]=await query("merge_"+graph,merge([a,b])) if isinstance(a,dict) and isinstance(b,dict) else None
            gold=dict(t,sources=sources)
            scores={g:verdict(v,gold) for g,v in answers.items()}
            paths=dict(CC=["cards"],self=["cards","review","revise"],serial=["a","b_serial","merge_serial"],NN=["a","b_NN","merge_NN"])
            result={}
            for policy,graph in {**{g:g for g in GRAPHS},"selector":plans[t["id"]],"difficulty":"NN" if len(t["fields"])>1 else "CC","task_router":decisions[t["id"]]["graph"]}.items():
                extra=[decisions[t["id"]]["receipt"]] if policy=="task_router" else []
                if graph is None:
                    result[policy]=dict(graph=None,**passing({"passed":False},extra))
                    continue
                receipts=extra+[calls[x] for x in paths[graph] if x in calls]
                result[policy]=dict(graph=graph,**passing(scores[graph],receipts))
            save(t["id"]+".json",dict(id=t["id"],meeting=t["meeting"],answers=answers,scores=scores,calls=calls,policies=result))
            print(t["id"],{k:(v["passed"],v["tokens"]) for k,v in result.items()},flush=True)


if __name__=="__main__":
    asyncio.run(run())
