"""Post-hoc two-witness audit, not a replacement for the primary endpoint."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile,ZIP_DEFLATED
from . import demo2_board_scope_transfer as run


def witnesses(lines):
    # Only return exact ranges, including intervening PDF row labels. Never invent a joined quote.
    def hits(predicate):
        candidates=[]
        for i in range(len(lines)):
            for n in range(1,min(6,len(lines)-i)+1):
                s="".join(lines[i:i+n]).replace(" ","")
                if predicate(s):
                    candidates.append((n,i));break
        if not candidates:
            return None
        shortest=min(n for n,_ in candidates)
        ix=[i for n,i in candidates if n==shortest]
        if len(ix)!=1: return None
        return [ix[0]+1,ix[0]+shortest]
    return {"meeting_date":hits(lambda x:"股东大会召开日期" in x and "2025年11月17日" in x),
            "agenda_row":hits(lambda x:"关于终止募投项目部分产线" in x and "资金专户管理的议案" in x)}


def audit(src,folder):
    read=lambda path:json.loads(path.read_bytes())
    docs=run.inputs(src)
    freeze=read(folder/"freeze.json")
    if (freeze["code_sha"]!=sha256(Path(run.__file__).read_bytes()).hexdigest()
        or any(freeze["files"][k]["input_sha"]!=sha256(s.encode()).hexdigest() or
               freeze["files"][k]["pdf_sha"]!=sha256((src/(k+".pdf")).read_bytes()).hexdigest() for k,s in docs.items())):
        raise ValueError("frozen documents or trial drift")
    original=read(folder/"scored.json")
    costs={"direct":["direct"],"self":["direct","self_check","self"],"serial":["read_A","read_BC_serial","serial"],
           "isolated":["read_A","read_BC_blind","isolated"]}
    lines=docs["B"].splitlines()
    ranges=witnesses(lines)
    data={}
    for arm,steps in costs.items():
        v=read(folder/(arm+".json"))["output"]
        if run.assess(v,docs)!=original[arm]:raise ValueError("score drift")
        key=list(run.FIELDS)[2];quote=re.sub(r"\s+","",v[key]["引句"])
        data[arm]=dict(whole=original[arm]["whole"],early_approval=original[arm]["early_approval"],
            values=sum(s["value_ok"] for s in original[arm]["fields"].values()),
            source_ids=sum(s["doc_ok"] for s in original[arm]["fields"].values()),
            located=sum(s["located"] for s in original[arm]["fields"].values()),
            quote_mentions_future_date="2025年11月17日" in quote,
            quote_mentions_motion="剩余募集资金" in quote and "专户管理" in quote,
            tokens=sum(read(folder/(s+".json"))["receipt"]["tokens"] for s in steps))
    return dict(routes=data,witness_ranges_in_frozen_B=ranges,
        diagnostic="post-hoc source lookup, one document only; exact line ranges in the bounded extracted text. Date and agenda row are distinct witnesses, not a contiguous quote. No claim of general entailment.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("src","folder","out","archive"):p.add_argument(k,type=Path)
    a=p.parse_args();summary=audit(a.src,a.folder);run.save(a.out,summary)
    with ZipFile(a.archive,"x",compression=ZIP_DEFLATED) as z:
        for path in sorted(a.folder.glob("*.json")):z.write(path,path.name)
        z.write(a.out,"witness-audit.json")
