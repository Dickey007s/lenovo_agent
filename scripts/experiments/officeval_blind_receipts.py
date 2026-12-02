"""Build score-free RWC01 audit packets. Keep the arm key outside reviewer packets."""
import hashlib
import json
from pathlib import Path
import random
import re
import unicodedata

ROOT=Path("outputs/officeval-blind-receipts-20261124")
RWC=Path("outputs/officeval-rwc01-20261124")
BASE=Path("outputs/officeval-core20-20261124/single")
def read(p):return json.loads(p.read_bytes())
def put(p,o):
    with p.open("x",encoding="utf8") as f:json.dump(o,f,ensure_ascii=False,indent=2)
def norm(s):return re.sub(r"\s+","",unicodedata.normalize("NFKC",s).casefold())
def main():
    (ROOT/"packets").mkdir(parents=True,exist_ok=False)
    records=[]
    for k in read(BASE/"manifest.json")["tasks"]:
        if read(BASE/k/"result.json")["status"]!="no_submission":continue
        instruction=read(Path("outputs/ov-full-data/tasks")/(k+".json"))["instruction"]
        hs=sorted((BASE/k).glob("step-*.json"),key=lambda p:int(p.stem.split("-")[-1]))
        history=[{"code":r["code"],"output":r["output"],"rc":r["rc"]} for r in map(read,hs)]
        for arm in ("A_raw","B_view","C_isolated"):
            src=RWC/arm/k/"step-1.json"; rec=read(src)
            seen=rec["output"][:6000] if rec["rc"]==0 else "Read failed; use original files."
            records.append((k,arm,dict(instruction=instruction,delivered=seen,history=history),hashlib.sha256(src.read_bytes()).hexdigest()))
    assert len(records)==45
    random.Random(758324).shuffle(records)
    key={}
    for i,(k,a,o,h) in enumerate(records,1):
        label=f"R{i:02}"
        put(ROOT/"packets"/(label+".json"),o)
        key[label]={"task":k,"arm":a,"receipt_sha256":h}
    put(ROOT/"key.json",key)
if __name__=="__main__":main()
