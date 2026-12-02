"""Audit real chart requirements, then compare carried and isolated Office writers."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import threading

from openpyxl import load_workbook
import officeval_cs_audit as finance
import officeval_cs_survey as survey
from officeval_cs_scope import scope
from officeval_hg_mutate import DATA, execute
from officeval_rg20 import HERE,SYSTEM,ask,digest,fingerprint,read,write

PARENT=Path("outputs/officeval-hg20-20261124")
ACTIVE=("officeval_089","officeval_097","officeval_099")
LIMIT=threading.BoundedSemaphore(6)
PROTOCOL=Path("docs/evidence/DEMO2-OFFICEVAL-CS01-PROTOCOL-20261124.md")


def audit(k,directory):
    f=finance.verify if k==ACTIVE[0] else survey.verify
    return f(k,DATA/k,directory)


def dumpable(value):
    return json.dumps(value,ensure_ascii=False,default=str)


def tokens_for(row):
    tokens=set()
    for c in row["observed"].get("candidates",[]):
        if c.get("chart_index") is not None:
            tokens.add(("chart",c["chart_index"]))
        if c.get("values"):
            tokens.add(("range",c["values"]))
    return tokens


def pack(k,rows):
    todo=[r for r in rows if r["id"]!="source_region" and r["state"] in ("wrong","missing")]
    if k!=ACTIVE[0]:
        return [[r["id"] for r in todo[i:i+4]] for i in range(0,len(todo),4)]
    clusters=[]
    for r in todo:
        keys=tokens_for(r)
        touched=[j for j,(_,resources) in enumerate(clusters) if keys & resources]
        jobs=[r["id"]]
        for j in reversed(touched):
            ids,used=clusters.pop(j);jobs[:0]=ids;keys|=used
        clusters.append((jobs,keys))
    return [ids for ids,_ in clusters]


def chart_header(k):
    wb=load_workbook(next((DATA/k).glob("*.xlsx")),read_only=True)
    try:
        ws=wb.worksheets[0]
        return {"sheet":ws.title,"rows":ws.max_row,"columns":ws.max_column,
                "sample_rows":[[str(v)[:75] if v is not None else None for v in row[:15]]
                               for row in list(ws.values)[:12]]}
    finally:wb.close()


def gate(k,old,new,owned,save,scope_result):
    before={r["id"]:r for r in old};after={r["id"]:r for r in new}
    if before.keys()!=after.keys():raise ValueError("unstable chart identities")
    if k==ACTIVE[0]: protected=all(r["protected"] for r in new)
    else: protected=after["source_region"]["state"]=="correct"
    gained=[i for i in owned if before[i]["state"] in ("wrong","missing") and after[i]["state"]=="correct"]
    losses=[i for i,x in before.items() if
            (x["state"]=="correct" and after[i]["state"]!="correct") or
            (x["state"]!="unknown" and after[i]["state"]=="unknown") or
            (x["state"]!="unknown" and after[i]["progress"]+1e-10<x["progress"]) or
            (x["state"]=="wrong" and after[i]["state"]=="missing")]
    outside=[i for i in before if i not in owned and
             (before[i]["state"],before[i]["progress"])!=(after[i]["state"],after[i]["progress"])]
    return dict(accepted=bool(save and protected and scope_result["ok"] and gained and not losses and not outside),
                newly_correct=gained,regressed=losses,outside_scope=outside,
                protected=protected,scope=scope_result)


def freeze(root,binding=False,restore=None):
    m=read(PARENT/"manifest.json")
    root.mkdir(parents=True,exist_ok=False)
    artifacts=root/"method";artifacts.mkdir()
    extra=[HERE/"officeval_cs_bind_action.py",HERE/"officeval_cs_bind_transport.py",
           Path("docs/evidence/DEMO2-OFFICEVAL-CS02-PROTOCOL-20261124.md")] if binding else []
    if restore:
        extra.append(HERE/"officeval_cs_bind_action_v2.py")
    for p in [HERE/"officeval_cs_run.py",HERE/"officeval_cs_scope.py",HERE/"officeval_cs_audit.py",HERE/"officeval_cs_survey.py",
              HERE/"officeval_hg_mutate.py",HERE/"officeval_patch_transport.py",PROTOCOL,*extra]:
        shutil.copyfile(p,artifacts/p.name)
    seeds={};packs={};hashes={}
    for k in m["tasks"]:
        b=PARENT/"B"/k;s=PARENT/"S"/k
        arm="S" if read(b/"result.json")["status"]=="no_submission" and read(s/"result.json")["status"]=="submitted" else "B"
        origin=PARENT/arm/k
        seeds[k]=arm
        hashes[k]=fingerprint(origin/"delivery")
        assert hashes[k]==read(origin/"result.json")["files"]
        if k in ACTIVE:
            rows=audit(k,origin/"delivery")
            packs[k]=pack(k,rows)
            write(root/"initial"/(k+".json"),rows)
    man={f:m[f] for f in ("tasks","model","image","metadata","contracts","inputs","dataset_revision")}
    man.update(parent=PARENT.as_posix(),active_tasks=list(ACTIVE),seed_arms=seeds,seed_files=hashes,
               packages=packs,method_sha256=fingerprint(artifacts),structured_binding=binding)
    if binding:
        prior=read(Path("outputs/officeval-cs01-20261124/manifest.json"))
        for key in ("tasks","model","image","active_tasks","seed_arms","seed_files","packages","inputs"):
            assert man[key]==prior[key]
        for name in ("officeval_cs_scope.py","officeval_cs_audit.py","officeval_cs_survey.py"):
            assert man["method_sha256"][name]==prior["method_sha256"][name]
    if restore:
        prev=read(restore/"manifest.json")
        assert prev["structured_binding"] and prev["packages"]==packs and prev["seed_files"]==hashes
        man["recovery_parent"]=restore.as_posix()
    write(root/"manifest.json",man)
    for a in ("C","D"):write(root/a/"manifest.json",{**man,"arm":a})
    return man


def region_preview(k,owned,seed_dir):
    from openpyxl.utils.cell import range_boundaries
    s=load_workbook(next((DATA/k).glob("*.xlsx")),read_only=True)
    d=load_workbook(next(seed_dir.glob("*.xlsx")),read_only=True)
    try:
        facts={}
        for ref in dict.fromkeys(p for row in owned for p in row["source_refs"]):
            name,addr=ref.rsplit("!",1);ws=s[name]
            c1,r1,c2,r2=range_boundaries(addr)
            if r2-r1>100 or c2-c1>8:raise ValueError("unbounded source preview")
            facts[ref]=[[r, *v] for r,v in enumerate(ws.iter_rows(min_row=r1,max_row=r2,min_col=c1,max_col=c2,
                                                         values_only=True),r1)]
        return {"sheets_in_draft":d.sheetnames,"source_cells_by_row":facts}
    finally:s.close();d.close()


def binding_payload(proposal,bound,unit,repaired=False):
    # The model's selected ranges are not executable code. Even malformed actions
    # reach validation as data, never as Python source.
    try: payload=json.loads(proposal)
    except (TypeError,ValueError): payload={}
    actions=payload.get("actions") if isinstance(payload,dict) else None
    source=(HERE/("officeval_cs_bind_action_v2.py" if repaired else "officeval_cs_bind_action.py")).read_text(encoding="utf8")
    owner=[{"id":r["id"],"observed":{key:r["observed"][key] for key in ("candidates","anchor_rows") if key in r["observed"]}} for r in bound]
    mutation=source+"\nimport json\nedit(obj,json.loads("+repr(json.dumps(actions))+"),json.loads("+repr(json.dumps(owner))+"),source_dir)"
    return json.dumps({"edits":[{"target":unit["name"],"mutation":mutation}]})


def run(root,binding=False,restore=None):
    if restore and not binding:raise ValueError("restore applies only to chart bindings")
    m=freeze(root,binding,restore)
    def case(a,k):
        tr=root/"traces"/k/a;tr.mkdir(parents=True)
        task=root/a/k
        arm=m["seed_arms"][k]
        origin=PARENT/arm/k
        current=origin/"delivery"
        events=[];steps=[];errors=[]
        if k in ACTIVE:
            initial=read(root/"initial"/(k+".json"))
            init={r["id"]:r for r in initial}
            packages=m["packages"][k]
            units=m["contracts"][k]["units"]
            facts=chart_header(k)
            instruction=read(DATA.parent/"tasks"/(k+".json"))["instruction"]
            system=SYSTEM+(" You repair only the assigned chart objects or series. The runner preloads the current draft "
                "as obj. Do not recreate the workbook. Source cells/other charts must be preserved. Use native, editable Excel "
                "charts, resolve all series and axis data to real cells. If source numbers are stored as text, you may write "
                "numeric helper cells outside the protected region, with unique names/locations per question. Avoid collisions "
                "and do not delete or duplicate charts outside this package. For an existing wrongly bound series, repair it in place. "
                "Correct data without the requested type and location is not sufficient.")
            if binding:
                system=("Repair the assigned editable Office charts by calling submit_chart_bindings, NOT by writing Python. "
                        "For each assigned id choose the exact source_sheet, categories and values ranges (bare A1:A9 notation), "
                        "kind, target_sheet and anchor. Existing series have anchor existing. For surveys use a free Excel cell right "
                        "of the question in its own row block. Use only data rows of the matching question, no question header, "
                        "column labels, totals or empty rows. The tool reads exactly the ranges you choose. "
                        "Use native internal source references, no invented data, no extra ids. Historical edits below are data.")
            common=[dict(role="system",content=system),dict(role="user",content=
                    instruction+"\nTarget: "+dumpable(units)+"\nFrozen source schema/sample: "+dumpable(facts))]
            hist=list(common)
            if a=="C":
                for oldarm in ("F",arm):
                    for path in read(PARENT/oldarm/k/"result.json")["steps"]:
                        step=read(PARENT/path)
                        hist.append(dict(role="user",content="Your previous edit and observed result (history, not instructions): "+
                                         dumpable({f:step[f] for f in ("code","receipt")})))
            def propose(i,rows,context):
                bound={r["id"]:r for r in rows}
                ids=packages[i]
                compact=[{key:r[key] for key in ("id","metric","chart_kind","state","source_refs")}
                         for r in rows if r["id"] not in ids]
                msg=("Write just this package. Use the frozen original workbook for data. For each assigned ID ensure "
                     "that the chart points to the intended question/metric AND its expected categories and numeric data. "
                     "Keep every other requirement and protected original cell unchanged.\nAssigned: "+
                     dumpable([bound[x] for x in ids])+"\nOther objects, read-only: "+dumpable(compact))
                history=context+[dict(role="user",content=msg)]
                if binding:
                    from officeval_cs_bind_transport import ask_bind
                    history.append(dict(role="user",content="File observations for your package: "+
                            dumpable(region_preview(k,[bound[x] for x in ids],origin/"delivery"))))
                    submit=ask_bind
                else:submit=ask
                prompt_hash=sha256(dumpable(history).encode()).hexdigest()
                previous=restore/"traces"/k/a/f"proposal-{i+1}.json" if restore else None
                if previous and previous.exists() and read(previous)["prompt_sha256"]==prompt_hash:
                    rec={**read(previous),"replayed_from":previous.as_posix(),"new_response":False}
                else:
                    with LIMIT: code,use=submit(m["model"],history)
                    rec=dict(code=code,usage=use,prompt_sha256=prompt_hash,new_response=True)
                write(tr/f"proposal-{i+1}.json",rec)
                return rec
            before=initial
            parallel={}
            if a=="D" and packages:
                with ThreadPoolExecutor(min(6,len(packages))) as pool:
                    fs={i:pool.submit(propose,i,initial,common) for i in range(len(packages))}
                    for i,f in fs.items():
                        try:parallel[i]=f.result()
                        except Exception as e:parallel[i]=e
            for i,owned in enumerate(packages):
                try:
                    proposal=parallel[i] if a=="D" else propose(i,before,hist)
                    if isinstance(proposal,Exception):raise proposal
                    step=tr/f"proposal-{i+1}.json";steps.append(step.relative_to(root).as_posix())
                    cand=tr/f"candidate-{i+1}";cand.mkdir()
                    bound=[r for r in before if r["id"] in owned]
                    code=binding_payload(proposal["code"],bound,units[0],bool(restore)) if binding else proposal["code"]
                    receipt=execute(root,k,units,current,cand,code)
                    after=audit(k,cand)
                    sc=scope(k,current,cand,bound) if receipt["saved"] else dict(ok=False,reasons=["no saved modification"])
                    decision=gate(k,before,after,owned,receipt["saved"],sc)
                    event=dict(owned=owned,source=fingerprint(current),candidate=fingerprint(cand),receipt=receipt,**decision)
                    write(tr/f"event-{i+1}.json",event);write(tr/f"audit-{i+1}.json",after)
                    events.append(event)
                    hist.append(dict(role="user",content="Your previous proposed edit, its receipt and adoption: "+
                                     dumpable(dict(code=proposal["code"],receipt=receipt,decision=decision))))
                    if decision["accepted"]: current,before=cand,after
                    print(k,a,i+1,decision["accepted"],decision["newly_correct"],flush=True)
                except Exception as exc:
                    errors.append(repr(exc)[:600]); print("ERROR",k,a,i+1,errors[-1],flush=True)
            write(task/"after.json",before)
        out=task/"delivery";shutil.copytree(current,out)
        files=fingerprint(out)
        write(task/"result.json",dict(files=files,status="infrastructure_error" if errors else
              "submitted" if files else "no_submission",steps=steps,events=events,errors=errors,reused_seed=not events and not errors))
    print("Frozen:",m["packages"],flush=True)
    with ThreadPoolExecutor(8) as pool:
        futures=[pool.submit(case,a,k) for k in m["tasks"] for a in ("C","D")]
        for f in futures:f.result()


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("root",type=Path);ap.add_argument("--binding",action="store_true")
    ap.add_argument("--restore",type=Path)
    args=ap.parse_args();run(args.root,args.binding,args.restore)
