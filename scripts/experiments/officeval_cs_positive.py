"""Post-hoc native writer; identical starting files, scopes and acceptance rules."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil

from officeval_cs_run import ACTIVE,HERE,PARENT,audit,gate
from officeval_cs_scope import scope
from officeval_hg_mutate import execute
from officeval_rg20 import digest,fingerprint,read,write


def main(root):
    m=read(root/"manifest.json")
    sources={k:HERE/("officeval_cs_finance_tool.py" if k==ACTIVE[0] else "officeval_cs_question_tool.py") for k in ACTIVE}
    write(root/"T"/"manifest.json",{**m,"arm":"T","posthoc":True,"model_calls":0,
          "writer_sha256":{k:digest(p) for k,p in sources.items()},
          "hypothesis":"deterministic editing from researcher-bound source requirements is sufficient for audited properties, not necessarily full benchmark quality"})
    def one(k):
        origin=PARENT/m["seed_arms"][k]/k/"delivery"
        current=origin;task=root/"T"/k
        events=[]
        if k in ACTIVE:
            before=read(root/"initial"/(k+".json"))
            trace=root/"traces"/k/"T";trace.mkdir(parents=True)
            units=m["contracts"][k]["units"]
            for n,ids in enumerate(m["packages"][k],1):
                assigned=[r for r in before if r["id"] in ids]
                code=sources[k].read_text(encoding="utf8")+"\nimport json\nedit(obj,json.loads("+repr(json.dumps(assigned))+"),source_dir)"
                payload=json.dumps({"edits":[dict(target=units[0]["name"],mutation=code)]})
                candidate=trace/f"candidate-{n}";candidate.mkdir()
                rc=execute(root,k,units,current,candidate,payload)
                after=audit(k,candidate)
                sc=scope(k,current,candidate,assigned)
                decision=gate(k,before,after,ids,rc["saved"],sc)
                event=dict(receipt=rc,owned=ids,candidate=fingerprint(candidate),source=fingerprint(current),**decision)
                write(trace/f"event-{n}.json",event);events.append(event)
                if decision["accepted"]:
                    before,current=after,candidate
            write(task/"after.json",before)
        out=task/"delivery";shutil.copytree(current,out);files=fingerprint(out)
        write(task/"result.json",dict(status="submitted" if files else "no_submission",
              files=files,events=events,steps=[],errors=[]))
        print(k,sum(e["accepted"] for e in events),len(events),flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one,m["tasks"]))


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("root",type=Path);main(ap.parse_args().root)
