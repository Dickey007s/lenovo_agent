"""Compare a status-aware reading instruction with the unchanged split endpoint, in process only."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from services.api.app.api.minutes_routes import router
from services.api.app.application import minutes_splitter
from services.api.app.config import get_settings
from .demo2_final_register import ORIGINAL, SHA, attempt, sha, write

ADDED = ("逐件按时间分辨：已有事项的进度、已形成的决定、本次明确认领或交接，以及后来关闭。"
         "有人在本次明确接手已有事项，即使只说接手编号，也保留为人工跟进，并引用能说明所指的原话。"
         "单纯沿用旧负责人、重复登记或已关闭，不新增。决议发布或改变业务状态，本身不是交给助手准备材料的委托；"
         "只有另有明确要求做只读交付，才按那项要求列入候选并引用它，不从决议倒推任务。")
ZH = [
    ("z1", "进度会上，旧台账 47 是门店手册，52 是布置清单，都还在跟。"),
    ("z2", "言舟：从今天起，47 由我接手。"),
    ("z3", "主持：本次决定发布五月版值班指引。"),
    ("z4", "会散前，52 已经关闭，不用继续。")
]
READ_REQUEST = ("z5", "另外请从《五月版值班指引》摘录改动条款，整理一份核对清单，仅供审阅。")


def run(src, out):
    cached=json.loads(src.read_bytes())
    rows=cached["rows"]
    original=minutes_splitter._SYSTEM.removesuffix(ADDED)
    if (cached["source_sha256"]!=SHA or len(rows)!=108 or tuple(r["id"] for r in rows[-6:])!=ORIGINAL
            or sha("\n".join(r["line"] for r in rows).encode())!=cached["input_sha256"]):
        raise ValueError("Wrong full meeting")
    settings=get_settings()
    if not settings.llm_api_key:
        raise ValueError("Model not configured")
    cases={"full":rows, "before_close":rows[:-6], **{
        k:[dict(id=i,line=t) for i,t in lines] for k,lines in (
            ("decision_only",ZH),("explicit_request",ZH+[READ_REQUEST]))}}
    # Known failure on the public minutes, new authored minimal pair, and both prompt orders.
    order=[("candidate","full"),("baseline","decision_only"),("candidate","explicit_request"),
           ("candidate","before_close"),("baseline","explicit_request"),("candidate","decision_only"),
           ("candidate","full"),("candidate","before_close")]
    out.mkdir(parents=True,exist_ok=False)
    write(out/"freeze.json",dict(original_sha256=sha(original.encode()),addition=ADDED,model=settings.llm_model,
        input_sha256={k:sha("\n".join(r["line"] for r in v).encode()) for k,v in cases.items()},order=order,
        expected={"full":"a01 and x043 separately human; no request derived from publication resolution; closed items absent",
                  "decision_only":"z2 human, no read-only output","explicit_request":"z2 human, z5 read-only; z4 never a task"},
        adoption="Do not adopt on this known source alone; preserve explicit read-only request and run prior full-meeting regression first."))
    app=FastAPI()
    app.include_router(router)
    with TestClient(app) as client:
        for i,(method,case) in enumerate(order,1):
            with patch.object(minutes_splitter,"_SYSTEM",original+(ADDED if method=="candidate" else "")):
                rec,obj=attempt(client,cases[case],"model",case)
            rec["arm"]=method
            write(out/f"receipt-{i}.json",rec)
            if obj is not None:
                write(out/f"response-{i}.json",obj)
            print(i,method,case,rec["http"],rec.get("method"),len(rec.get("human",[])),len(rec.get("candidates",[])),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache",type=Path)
    p.add_argument("new_directory",type=Path)
    args=p.parse_args()
    run(args.cache,args.new_directory)
