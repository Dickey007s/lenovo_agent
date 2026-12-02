"""AMI v1.6.2 participant notes vs separate annotator actions. Split only; never starts tasks."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import httpx

from .replay_demo2_manifest_v2 import ROOT, digest

CASES = {"IS1003b":"C","ES2005b":"C"}
NAMES = {"David Jordan":"Colleague One","Baba":"Colleague Two","Florent Monay":"Colleague Three",
         "Raj":"Colleague R","Helen":"Colleague H","Arlo":"Colleague A"}
SECTIONS = {"participant_abstract":"Summary","participant_actions":"Actions",
            "participant_decisions":"Decisions","participant_problems":"Issues"}
PROVENANCE = {"credit":"AMI Meeting Corpus, manual annotations v1.6.2, Edinburgh / AMI Consortium",
    "release":"https://groups.inf.ed.ac.uk/ami/download/",
    "license":"https://creativecommons.org/licenses/by/4.0/",
    "adaptations":"XML sentences reflowed; encoding artifacts removed; identified names aliased; section labels displayed. No translation."}


def cleaned(s):
    for name,alias in NAMES.items():
        s=re.sub(r"\b"+re.escape(name)+r"\b",alias,s,flags=re.I)
    return " ".join(s.replace("Â\xa0"," ").replace("Â"," ").split())


def notes(z,meeting,person):
    name=f"participantSummaries/{meeting}.{person}.summ.xml"
    x=ET.fromstring(z.read(name))
    return {SECTIONS[e.tag]:[s for child in e if (s:=cleaned("".join(child.itertext())))]
            for e in x if e.tag in SECTIONS}


def inputs(z,key,pm):
    doc=notes(z,key,pm)
    base="Project manager's meeting notes\n"+"\n".join(
        h+":\n"+"\n".join(lines) for h,lines in doc.items() if lines)
    supplementary=[]
    for p in "ABCD":
        if p==pm: continue
        lines=notes(z,key,p).get("Actions",[])
        if lines:
            supplementary.append(f"Additional participant {p}, actions recorded:\n"+"\n".join(lines))
    return {"pm":base,"with_participants":base+"\n"+"\n".join(supplementary)}


def refs(z,key):
    actions=ET.fromstring(z.read("abstractive/"+key+".abssumm.xml")).find("actions")
    return [{"id":e.attrib["{http://nite.sourceforge.net/}id"],"text":cleaned("".join(e.itertext()))} for e in actions]


def run(archive,holdout=False):
    cases={"ES2006b":"C"} if holdout else CASES
    out=ROOT/"outputs/research"/(("demo2-ami-holdout-" if holdout else "demo2-ami-minutes-")+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    out.mkdir(parents=True,exist_ok=False)
    def write(name,obj):
        with (out/name).open("x",encoding="utf8") as f: json.dump(obj,f,ensure_ascii=False,indent=2)
    with ZipFile(archive) as z:
        variants={m:inputs(z,m,p) for m,p in cases.items()}
        reference={m:refs(z,m) for m in cases}
    for pair in variants.values():
        if not all(10<=len(s)<=6000 for s in pair.values()):raise ValueError("outside product limit")
    write("freeze.json",dict(provenance=PROVENANCE,sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        minutes=variants,annotator_actions=reference,selection=("next eligible Edinburgh phase-b meeting after ES2005b; no prompt changes" if holdout else "two purposively chosen scenario meetings; not a random sample"),
        standard="Separate reference-action coverage from absence in the submitted minutes. Actor and object both required; mere theme is insufficient. Reference is not exhaustive. Preserve contradictions; an AI suggestion is not a human acceptance."))
    with httpx.Client(base_url="http://127.0.0.1:8048",trust_env=False,timeout=100) as client:
        for i,(meeting,pair) in enumerate(variants.items()):
            for arm in (list(pair) if i==0 else list(reversed(pair))):
                text=pair[arm]
                response=client.post("/v1/harness/minutes/split",json={"minutes":text})
                row=dict(meeting=meeting,arm=arm,chars=len(text),input_digest=digest(text),http=response.status_code,
                         response=response.json())
                write(meeting+"-"+arm+".json",row)
                print(meeting,arm,len(text),response.status_code,row["response"].get("method"),flush=True)
    print(out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--holdout",action="store_true")
    args=p.parse_args()
    run(args.archive,args.holdout)
