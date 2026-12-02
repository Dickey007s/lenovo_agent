"""Re-score stored answers, keep the original strict endpoint, export both receipt sets."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from . import demo2_notice_transfer as trial
from . import demo2_notice_no_card as ablation


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def relaxed(out):
    result=deepcopy(out)
    cell=result.get("会议室") if isinstance(result,dict) else None
    if isinstance(cell,dict) and isinstance(cell.get("值"),str):
        match=re.fullmatch(r"([0-9]+)室",cell["值"])
        if match:
            cell["值"]=match.group(1)
    return result


def evaluate(main,extra):
    read=lambda path: json.loads(path.read_bytes())
    f=read(main/"freeze.json")
    af=read(extra/"freeze.json")
    if (digest(trial.CASES)!=f["cases_sha"] or digest(Path(trial.__file__))!=f["code_sha"]
            or digest(main/"freeze.json")!=af["parent"] or digest(Path(ablation.__file__))!=af["code_sha"]):
        raise ValueError("frozen inputs changed")
    report={}
    for case in read(trial.CASES):
        uid=case["id"]
        row=read(main/f"{uid}.json"); ac=read(extra/f"{uid}.json")
        p=f["plans"][uid]
        if p!={"cards":trial.indicators(case),"review":trial.decide(case,trial.indicators(case))}:
            raise ValueError("routing drift")
        outs={**row["outputs"],"no_card":ac["out"]}
        sels={"draft":["draft"],"serial":["draft","serial"],"blind":["draft","blind"],
              "patch_blind":["draft"]+(["blind"] if p["review"] else []),
              "patch_serial":["draft"]+(["serial"] if p["review"] else []),"no_card":["no_card"]}
        receipts={**row["receipts"],"no_card":ac["receipt"]}
        for route,out in outs.items():
            s=trial.score(out,case)
            if s!=(ac["score"] if route=="no_card" else row["scores"][route]):
                raise ValueError("score drift")
            if route.startswith("patch_"):
                donor=outs[route.removeprefix("patch_")]
                reconstructed={**outs["draft"],**{k:donor[k] for k in p["review"]}}
                if out!=reconstructed:
                    raise ValueError("patch drift")
            data=report.setdefault(route,dict(whole=0,semantic=0,fields=0,calls=0,tokens=0,
                unsupported=0,false_stop=0,won_vs_draft=[],lost_vs_draft=[],failed=[]))
            data["whole"]+=s["whole"]
            data["semantic"]+=trial.score(relaxed(out),case)["whole"]
            data["fields"]+=sum(r["value_ok"] and r["refs_ok"] for r in s["cells"])
            data["unsupported"]+=sum(r["unsupported"] for r in s["cells"])
            data["false_stop"]+=sum(r["false_stop"] for r in s["cells"])
            data["calls"]+=len(sels[route])
            data["tokens"]+=sum(receipts[r]["tokens"] for r in sels[route])
            if s["whole"]!=row["scores"]["draft"]["whole"]:
                data["won_vs_draft" if s["whole"] else "lost_vs_draft"].append(uid)
            if not s["whole"]:
                data["failed"].append(uid)
    return dict(projects=len(f["plans"]),model=f["model"],routes=report,
        quality="strict: all three values and exact supporting sections; semantic: post-hoc numeric room suffix only",
        cost="standalone policy replay using actual billed steps, not an extra set of calls; full blind includes discarded first draft",
        design="same task, short paraphrases not verbatim full notices; suggested office tasks not actual meeting minutes; one pass, no human effects")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("main","extra","summary","archive"): parser.add_argument(key,type=Path)
    args=parser.parse_args()
    report=evaluate(args.main,args.extra)
    trial.save(args.summary,report)
    with ZipFile(args.archive,"x",compression=ZIP_DEFLATED) as zipf:
        for folder,label in ((args.main,"paired"),(args.extra,"no_card")):
            for path in sorted(folder.glob("*.json")):
                zipf.write(path,label+"/"+path.name)
        zipf.write(trial.CASES,trial.CASES.name)
        zipf.write(args.summary,"summary.json")
