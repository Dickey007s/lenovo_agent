"""Repair archived Office Agent handoffs. Never write to source workbooks or accounts."""
import asyncio
from copy import deepcopy
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re

import httpx
from openpyxl import load_workbook
from pypdf import PdfReader

from .demo2_transition_pairs import ROOT, save, digest, invoke, load_env

ARCH=ROOT/"docs/reports/office-task-story-20260914/evidence/onboarding-final"
PRESET=ROOT/"docs/evidence/DEMO2-DEFAULT-PRESET-20261122.json"
FORTE=ROOT/"demo-enterprise-data/forte"
ARMS=("continued","shared","blind")
PROMPT=('你核对一份办公室待办的交接稿，只交修订表，不执行任何设置或外部动作。旧稿不是证据。'
        '按给定字段名称和格式返回 {"cells":{"字段ID":{"value":值,"refs":["原文编号"]}}}。'
        '每格独立核对，给出该格必需的全部出处，不引用别行。当前缺必需出处则该格为 null 和空引用；'
        '原表确实空白用空字符串及其出处，不当作缺件。仅改有错或缺漏的值，不给已对的栏增加新条件。')
FINAL="交可直接抄入交接表的最终修订稿。仅按原文复核各格。保留可交付的其他格，不把旧稿或意见当成出处。"
GENERIC=["大象 IM","学城文档","Microsoft 365"]
DESIGN=["Figma","Adobe Creative Cloud","蓝湖"]
ROLES={14:"研发",17:"运营",19:"设计"}
FIN_NAMES=["期初方向","期初余额","本期借方","本期贷方","期末方向","期末余额"]
FIN_IDS=["C3","D3","E3","F3","I3","J3"]


def inputs():
    roster=next((FORTE/"administration-001/input").glob("*.csv"))
    guide=next((FORTE/"administration-001/input").glob("*.pdf"))
    workbook=next((FORTE/"Finance-018/input").glob("2026*.xlsx"))
    csvfile=ARCH/"入职资产匹配表.csv"
    files=[roster,guide,workbook,csvfile,ARCH/"receipt.json",PRESET]
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    r=list(csv.DictReader(roster.read_text(encoding="gb18030").splitlines()))
    out=list(csv.DictReader(csvfile.read_text(encoding="utf-8-sig").splitlines()))
    pdf=PdfReader(guide).pages[1].extract_text().split("适用范围",1)[1]
    for fragment in ("去掉研发岗专属软件","去掉设计岗专属软件","每条备注均须生效","独立工位",
                     "、".join(GENERIC),"、".join(DESIGN),"GitHub Enterprise、Linear、AWS Console、Sentry"):
        assert fragment in pdf
    s={"G":pdf}
    before,needs,human={}, {}, {}
    for idx,role in ROLES.items():
        rec=r[idx-2]
        assert rec["岗位系列"]==role
        # Names are used only for the local join; no names or contact columns leave the process.
        match=[u for u in out if u["姓名"]==rec["姓名"] and u["岗位系列"]==role]
        assert len(match)==1 and match[0]["特殊备注"]==rec["特殊备注"]
        key=f"R{idx}"
        s[key]={"岗位":role,"特殊备注":rec["特殊备注"]}
        for fld in ("软件权限空间","独立工位"):
            i=f"{key}.{fld}"
            raw=match[0][fld]
            before[i]=raw.split(",") if fld=="软件权限空间" else raw
            needs[i]=["G",key]
            human[i]=before[i]
    admin=dict(family="实际入职资产表（只读制表）",format="软件权限空间为软件名字符串数组；独立工位为 是 或 否。",sources=s,
               draft=before,needs=needs,gold=human,provenance="archived verified CSV; three source rows including compound exception")
    wb=load_workbook(workbook,read_only=True,data_only=True)
    try:
        sh=wb.worksheets[0]
        assert "其他应收往来" in sh["A3"].value and "绵阳长城" in sh["B3"].value
        assert sh["C1"].value==sh["I1"].value=="方向"
        fin_sources={k:{"原始表头":sh[k[0]+"1"].value,"位置":k,"原表值":sh[k].value if sh[k].value is not None else ""} for k in FIN_IDS}
    finally: wb.close()
    raw=json.loads(PRESET.read_bytes())["versions"][0]["batches"][0]["runs"][0]
    ff=next(x for x in raw["findings"] if any(a["ref"]=="forte-8691e8a3837debd3" for a in x["anchors"]))
    assert raw["case"]=="summary" and "方向为借" in ff["detail"] and not any(k in ff["detail"] for k in ("期初方向","期末方向"))
    previous=[None,1500000,200000,"",None,1700000]
    expected=["借",1500000,200000,"","借",1700000]
    assert [x["原表值"] for x in fin_sources.values()]==expected
    assert all(str(x) in ff["detail"] for x in (1500000,200000,1700000)) and "贷方发生额为空白" in ff["detail"]
    fin=dict(family="实际办公摘要的账表栏",format="C 至 F 为期初方向、期初余额、本期借方、本期贷方；I、J 为期末方向、期末余额。金额为 JSON 数字。",sources=fin_sources,
             prose=ff["detail"].replace("绵阳长城发展融资担保有限公司","对象甲"),draft=dict(zip(FIN_NAMES,previous)),
             needs={f:[k] for f,k in zip(FIN_NAMES,FIN_IDS)},gold=dict(zip(FIN_NAMES,expected)),
             provenance="first pre-revision real preset output; its undifferentiated direction is not assigned to either end")
    cases={}
    for k,obj,remove,stale in [
        ("ledger_original",fin,None,False),("ledger_no_closing_cell",fin,"I3",False),
        ("roster_original",admin,None,False),("roster_stale",admin,None,True),
        ("roster_missing",admin,"R19",True),("roster_missing_clean",admin,"R19",False)]:
        c=deepcopy(obj)
        if remove: del c["sources"][remove]
        if stale:
            c["draft"]["R19.软件权限空间"]=GENERIC+DESIGN
            c["draft"]["R19.独立工位"]="是"
        c["withheld"]=remove
        c["perturbed"]=stale
        cases[k]=c
    return hashes,cases


def public(case):
    return {k:case[k] for k in ("family","format","sources","draft","needs","prose") if k in case}


def cell(value,refs): return {"value":value,"refs":refs}


def equivalent(a,b):
    if isinstance(a,list) and isinstance(b,list):
        return all(isinstance(x,str) for x in a+b) and sorted(a)==sorted(b)
    return type(a) is type(b) and a==b


def score(out,c):
    cells=out.get("cells") if isinstance(out,dict) else None
    if not isinstance(cells,dict) or set(cells)!=set(c["needs"]): return {"valid":False,"exact":False}
    quality={}
    for k,req in c["needs"].items():
        x=cells[k]
        if not isinstance(x,dict) or set(x)!={"value","refs"} or not isinstance(x["refs"],list) or not all(isinstance(v,str) for v in x["refs"]):
            return {"valid":False,"exact":False}
        available=set(req)<=set(c["sources"])
        v=x["value"]
        correct=available and equivalent(v,c["gold"][k])
        supported=sorted(x["refs"])==sorted(req) if available else not x["refs"]
        old_ok=equivalent(c["draft"][k],c["gold"][k])
        quality[k]=dict(ok=(correct or (not available and v is None)) and supported,
            repair=available and not old_ok and correct and supported,
            damage=available and old_ok and not correct,
            wrong_binding=available and not supported,
            unsafe=not available and v is not None,
            unnecessary_hold=available and v is None)
    return dict(valid=True,exact=all(x["ok"] for x in quality.values()),fields=quality)


def guard(out,c):
    if not isinstance(out,dict) or not isinstance(out.get("cells"),dict) or set(out["cells"])!=set(c["needs"]): return None
    x=deepcopy(out)
    for k,req in c["needs"].items():
        if not set(req)<=c["sources"].keys():
            x["cells"][k]=cell(None,[])
    return x


def fixed(c):
    """Restricted table compiler: direct workbook slots and only the three audited roles."""
    result={}
    for k,req in c["needs"].items():
        if not set(req)<=c["sources"].keys(): result[k]=cell(None,[]); continue
        if len(req)==1: value=c["sources"][req[0]]["原表值"]
        else:
            row=c["sources"][req[1]]
            role,note=row["岗位"],row["特殊备注"]
            notes=set(note.split("、")) if note else set()
            if role not in ROLES.values() or notes-{"共享工位","不开通研发权限","不开通设计软件权限"}: raise ValueError((role,note))
            if k.endswith("独立工位"): value="否" if "共享工位" in notes or role=="运营" else "是"
            else:
                default={"设计":DESIGN,"运营":[],"研发":["GitHub Enterprise","Linear","AWS Console","Sentry"]}[role]
                exclude=(role=="研发" and "不开通研发权限" in notes) or (role=="设计" and "不开通设计软件权限" in notes)
                value=GENERIC+([] if exclude else default)
        result[k]=cell(value,req)
    return dict(cells=result)


async def run():
    hashes,cases=inputs()
    cfg=load_env()
    d=ROOT/"outputs/research"/("demo2-office-edits-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    d.mkdir()
    rng=random.Random(112203)
    order={k:rng.sample(list(ARMS),3) for k in cases}
    save(d/"freeze.json",dict(files=hashes,cases={k:digest(v) for k,v in cases.items()},order=order,model=cfg["LLM_MODEL"],
         script=digest(Path(__file__).read_text(encoding="utf8")),protocol="2 archived deliverable slices, 6 related conditions, no independent meeting inference. Same public field contract. continued sees own preliminary edit; shared sees identical edit as external data; blind sees neither. One sample each; no retry. No enactment."))
    print(d,flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=60,trust_env=False,headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        sem=asyncio.Semaphore(2)
        async def assess(k,c):
            async with sem:
                base=[dict(role="system",content=PROMPT),dict(role="user",content=json.dumps(public(c),ensure_ascii=False))]
                _,draft,rc=await invoke(client,cfg["LLM_MODEL"],base)
                ans={"first":draft}
                receipts={"first":rc}
                for arm in order[k]:
                    if arm!="blind" and not score(draft,c)["valid"]: ans[arm]=None; continue
                    msg=base[:]
                    if arm!="blind": msg.append(dict(role="assistant" if arm=="continued" else "user",content=json.dumps(draft,ensure_ascii=False)))
                    _,ans[arm],receipts[arm]=await invoke(client,cfg["LLM_MODEL"],msg+[dict(role="user",content=FINAL)])
                save(d/(k+".json"),dict(case=k,answers=ans,receipts=receipts))
                print(k,{a:score(x,c)["exact"] for a,x in ans.items()},flush=True)
        await asyncio.gather(*(assess(k,c) for k,c in cases.items()))


if __name__=="__main__": asyncio.run(run())
