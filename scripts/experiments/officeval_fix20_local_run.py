"""FIX20-04: one controller, different permissions, a no-model local baseline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import urllib.error
import urllib.request

import officeval_fix20_generate03 as prev
import officeval_fix20_local_chart as chart
import officeval_fix20_local_office as office

HERE = Path(__file__).resolve().parent
OUT = prev.OUT.parent/"officeval-fix20-04-20261125"
PROTOCOL = prev.REPO/"docs/evidence/DEMO2-FIX20-04-PROTOCOL.md"
M = prev.CS02R/"manifest.json"
DUMP, READ, SHA = prev.dump, prev.read, prev.sha


def methods():
    paths = [Path(__file__), Path(chart.__file__), Path(office.__file__), Path(prev.__file__),
             HERE/"officeval_cs_audit.py", HERE/"officeval_cs_survey.py",
             HERE/"officeval_cs_finance_tool.py", HERE/"officeval_rg_mutate.py",
             HERE/"officeval_hg_mutate.py", PROTOCOL, M]
    return {p.name:SHA(p) for p in paths}


def origin(t,u):
    seed = prev.CS04/t/"delivery"/u["name"]
    if seed.is_file():
        return seed
    if u.get("base"):
        return prev.DATA/"task_files"/t/u["base"]
    return None


def adapter(t,instruction,src):
    if src.suffix.lower() == ".xlsx":
        return chart,(t,instruction,prev.DATA/"task_files"/t)
    return office,(instruction,)


def freeze():
    m = READ(M)
    last = READ(prev.OUT/"freeze.json")
    if SHA(M) != last["cs02r_manifest_sha256"] or last["tasks"] != m["tasks"] or len(m["tasks"]) != 20:
        raise ValueError("fixed panel changed")
    records = {}
    for t in m["tasks"]:
        pf = prev.OUT/"packets"/(t+".json")
        p = READ(pf)
        if SHA(pf) != last["packets"][t] or p["starting_C_files"] != prev.digest_files(prev.CS04/t/"delivery"):
            raise ValueError("packet/seed drift: "+t)
        if prev.digest_files(prev.DATA/"task_files"/t) != m["inputs"][t]:
            raise ValueError("source drift: "+t)
        rows = []
        for unit in p["units"]:
            target, src = unit["name"],origin(t,unit)
            if Path(target).name != target:
                raise ValueError("invalid target")
            found = []
            if src and src.is_file():
                mod,args = adapter(t,p["instruction"],src)
                found = mod.inspect(*args,src)
            if not found:
                found = [{"id":"unsupported","state":"unknown","evidence":"No supported check for this target and instruction."}]
            for r in found:
                if r["state"] not in {"met","missing","unknown"}:
                    raise ValueError("invalid check state")
                rows.append({"key":f"U{len(rows)+1:03}", "target":target, "id":r["id"],
                             "state":r["state"],"eligible":r["state"]=="missing" and r.get("eligible",True),
                             "evidence":r["evidence"]})
        identities = [(r["target"],r["id"]) for r in rows]
        if len(set(identities)) != len(identities):
            raise ValueError("duplicate object requirement")
        records[t] = {"packet_sha256":SHA(pf),"rows":rows,
                      "eligible":any(r["eligible"] for r in rows)}
    OUT.mkdir(exist_ok=False)
    DUMP(OUT/"freeze.json",{"methods":methods(),"tasks":m["tasks"],"cases":records})
    DUMP(OUT/"manifest.json",{"experiment":"FIX20-04","tasks":m["tasks"],
         "cs02r_manifest_sha256":SHA(M),"freeze_sha256":SHA(OUT/"freeze.json")})
    print("frozen:",[(t[-3:],sum(r["state"]=="missing" for r in v["rows"])) for t,v in records.items()])


def choose_ids(cfg,msgs):
    tool = {"name":"select_local_repairs","description":"Select verified missing IDs to repair; [] means abstain.",
            "parameters":{"type":"object","properties":{"ids":{"type":"array","items":{"type":"string"}}},"required":["ids"]}}
    body = dict(model=cfg["LLM_MODEL"],messages=msgs,tools=[dict(type="function",function=tool)],
                tool_choice=dict(type="function",function={"name":tool["name"]}),max_tokens=12000,thinking={"type":"disabled"})
    req = urllib.request.Request(cfg["LLM_BASE_URL"].rstrip("/")+"/chat/completions",
                data=json.dumps(body).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+cfg["LLM_API_KEY"]})
    att = {"request_attempts":1,"http_status":None,"usage":None,"tool_returned":False}
    try:
        with urllib.request.urlopen(req,timeout=240) as resp:
            att["http_status"]=resp.status
            payload=json.load(resp)
        att["usage"]=payload.get("usage")
        calls = payload["choices"][0]["message"].get("tool_calls") or []
        att["tool_returned"]=bool(calls)
        if len(calls)!=1 or calls[0]["function"]["name"]!=tool["name"]:
            raise ValueError("wrong tool")
        ids=json.loads(calls[0]["function"]["arguments"])["ids"]
        if not isinstance(ids,list) or not all(isinstance(x,str) for x in ids) or len(ids)!=len(set(ids)):
            raise ValueError("invalid ID list")
        return ids,att,None
    except Exception as exc:
        if isinstance(exc,urllib.error.HTTPError):
            att["http_status"]=exc.code
        return [],att,type(exc).__name__


def publish(stage,folder,t,p,saved):
    if not saved:
        return {}
    for u in p["units"]:
        f=stage/u["name"]
        if not f.exists():
            src=origin(t,u)
            if not src or not src.is_file():
                return {}
            shutil.copyfile(src,f)
    files = prev.digest_files(stage)
    if set(files)!={u["name"] for u in p["units"]} or files==p["starting_C_files"]:
        return {}
    for name in files:
        shutil.copyfile(stage/name,folder/name)
    return files


def run_one(t,arm,case,p,cfg):
    folder=OUT/arm/"tasks"/t
    folder.mkdir(parents=True,exist_ok=False)
    delivery=folder/"delivery"
    delivery.mkdir()
    rows=case["rows"]
    missing={r["key"]:r for r in rows if r["eligible"]}
    evidence="\nPublic pre-edit checks (unknown is not failure; not a whole-task verdict):\n"+json.dumps(rows,ensure_ascii=False)
    msgs=prev.messages(p,"C")
    att={"request_attempts":0,"usage":None,"tool_returned":False,"http_status":None}
    ids=[]; saved=[]; log={}; failure=None
    with tempfile.TemporaryDirectory(prefix="fix20_04_") as tmp:
        stage=Path(tmp)
        if arm=="F":
            msgs[-1]["content"]+=evidence
            edits,att,failure=prev.call_once(cfg,msgs)
            if edits:
                valid,rejected,unused=prev.normalize(edits,p["units"])
                log["rejected_edit_targets"]=rejected
                if valid:
                    units=[u for u in p["units"] if u["name"] in {e["target"] for e in valid}]
                    try:
                        log["executor"]=prev.executor.execute(prev.CS02R,t,units,prev.CS04/t/"delivery",stage,
                                json.dumps({"edits":valid},ensure_ascii=False))
                        if log["executor"]["rc"]==0:
                            saved=log["executor"]["saved"]
                        else:
                            failure="executor_nonzero"
                    except Exception as exc:
                        failure="executor:"+type(exc).__name__; log["detail"]=str(exc)[:500]
        elif missing:
            if arm=="A":
                ids=list(missing)
            else:
                msgs[0]["content"]="You are the Office task controller. Only select_local_repairs is available. Select only confirmed missing IDs whose bounded repairs serve the user's instruction. Other items must not be edited. Return [] if necessary."
                msgs[-1]["content"]=msgs[-1]["content"].split("\n\nSubmit one executable edit")[0]+evidence
                ids,att,failure=choose_ids(cfg,msgs)
            if not set(ids)<=missing.keys():
                failure="unowned_id"
            if not failure:
                for u in p["units"]:
                    picked=[missing[k]["id"] for k in ids if missing[k]["target"]==u["name"]]
                    if not picked:
                        continue
                    src=origin(t,u); dst=stage/u["name"]; mod,args=adapter(t,p["instruction"],src)
                    try:
                        changed=mod.apply(*args,src,dst,picked)
                        if not changed or not set(changed)<=set(picked) or not dst.is_file() or not mod.verify(*args,src,dst,picked):
                            failure="local_guard_no_verified_progress"; break
                        log[u["name"]]={"changed":changed}
                        saved.append(u["name"])
                    except Exception as exc:
                        failure="local_guard:"+type(exc).__name__; log["detail"]=str(exc)[:500]; break
        files=publish(stage,delivery,t,p,saved) if not failure else {}
    status="submitted" if files else ("failed" if failure else "abstain" if arm!="F" else "no_change")
    att.update(request_sha256=hashlib.sha256(json.dumps(msgs,ensure_ascii=False).encode()).hexdigest() if att["request_attempts"] else None,
               failure_category=failure,selected=ids,action_receipts=log)
    DUMP(folder/"attempt.json",att)
    DUMP(folder/"result.json",{"task_id":t,"arm":arm,"status":status,"files":files,"eligible":bool(missing),
        "candidate_available":bool(files),"seed_files":p["starting_C_files"],"selected":ids,
        "changed_files":saved if files else [],"failure_category":failure,"freeze_sha256":SHA(OUT/"freeze.json")})
    print(t,arm,status,flush=True)


def run():
    frozen=READ(OUT/"freeze.json"); cfg=prev.config()
    if methods()!=frozen["methods"] or any((OUT/a).exists() for a in ("F","L","A")):
        raise ValueError("method drift or already started")
    def task(pair):
        index,t=pair; c=frozen["cases"][t]; path=prev.OUT/"packets"/(t+".json"); p=READ(path)
        if SHA(path)!=c["packet_sha256"] or prev.digest_files(prev.CS04/t/"delivery")!=p["starting_C_files"] or prev.digest_files(prev.DATA/"task_files"/t)!=p["input_files"]:
            raise ValueError("input changed")
        for arm in (("A","F","L") if index%2==0 else ("L","F","A")):
            run_one(t,arm,c,p,cfg)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(task,enumerate(frozen["tasks"])))
    if methods()!=frozen["methods"]:
        raise ValueError("method changed during generation")
    DUMP(OUT/"generation-complete.json",{"tasks":frozen["tasks"],"freeze_sha256":SHA(OUT/"freeze.json"),
        "results":{a:{t:SHA(OUT/a/"tasks"/t/"result.json") for t in frozen["tasks"]} for a in ("A","F","L")}})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("step",choices=["freeze","run"])
    (freeze if parser.parse_args().step=="freeze" else run)()
