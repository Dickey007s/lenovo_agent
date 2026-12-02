"""One real corporate meeting record family, scored at its historical cutoff."""
import argparse
import asyncio
from hashlib import sha256
from pathlib import Path
import re

import httpx
from .demo2_notice_transfer import messages, load_env, invoke, save

URLS={k:"https://static.cninfo.com.cn/finalpage/"+s for k,s in {
    "A":"2025-11-01/1224780512.PDF","B":"2025-11-01/1224780513.PDF","C":"2025-11-11/1224796890.PDF"}.items()}
FIELDS={"旧永久补流案在第一次临时股东大会":["表决通过","表决否决","取消审议","待核"],
        "新专户方案的董事会同意票数":["7","0","待核"],
        "新专户方案的股东会进展":["已经通过","已经否决","已列下次议程但暂无该次表决结果","待核"],
        "第一次临时股东大会回购股份用途变更案":["表决通过","表决否决","取消审议","待核"]}
GOLD=[("取消审议","A"),("7","A"),("已列下次议程但暂无该次表决结果","B"),("表决通过","C")]
TASK="替办公室整理一份截至2025-11-11收盘归档时的四栏会议状态交接单。只用所附公司记录，不查询之后的实际结果。"
FINAL='输出严格 JSON，顶层直接为各栏名，每栏为 {"值":"选项原文","来源":"最直接的一份文件编号","引句":"该文件的一段简短连续原文"}。不要用后见之明。'
NOTE='你是只读核对者。返回简短 JSON 笔记，按实际能支持的栏目给值、文件号和原文。没覆盖的栏目不要猜。'


def inputs(folder):
    result={}
    for k in URLS:
        txt=(folder/(k+".txt")).read_text(encoding="utf8")
        if not (folder/(k+".pdf")).read_bytes().startswith(b"%PDF-"):
            raise ValueError("invalid PDF")
        if k=="B":
            txt=re.split(r"三、\s*股东大会投票注意事项",txt,maxsplit=1)
            if len(txt)!=2: raise ValueError("missing B boundary")
            txt=txt[0]
        if k=="C":
            txt=txt.partition("涉及重大事项")
            if not txt[1]: raise ValueError("missing C boundary")
            txt=txt[0]
        result[k]=txt.strip()
    return result


def assess(out,docs):
    rows={}
    strict=isinstance(out,dict) and set(out)==set(FIELDS)
    norm=lambda s:re.sub(r"\s+","",s)
    for (key,options),(val,ref) in zip(FIELDS.items(),GOLD,strict=True):
        c=out.get(key) if isinstance(out,dict) else None
        c=c if isinstance(c,dict) else {}
        cite=c.get("来源");q=c.get("引句")
        located=(isinstance(cite,str) and cite in docs and isinstance(q,str) and len(norm(q))>=3
                 and norm(q) in norm(docs[cite]))
        rows[key]=dict(value_ok=c.get("值")==val,doc_ok=cite==ref,located=located,
            known=c.get("值") in options,shape=set(c)=={"值","来源","引句"})
    return dict(whole=strict and all(all(row.values()) for row in rows.values()),fields=rows,
        early_approval=isinstance(out,dict) and isinstance(out.get(list(FIELDS)[2]),dict)
        and out[list(FIELDS)[2]].get("值")=="已经通过")


async def run(source,dest):
    docs=inputs(source);cfg=load_env()
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/"freeze.json",dict(model=cfg["LLM_MODEL"],urls=URLS,cutoff="2025-11-11",
        task=TASK,fields=FIELDS,gold=GOLD,read_packs=[["A"],["B","C"]],
        code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),
        files={k:dict(pdf_sha=sha256((source/(k+".pdf")).read_bytes()).hexdigest(),
            input_sha=sha256(v.encode()).hexdigest(),input_chars=len(v)) for k,v in docs.items()},
        outcome="one meeting family, frozen four-field handoff; all options, primary docs and located quotes required; no repair"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=65,trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def call(key,prompt,refs,**data):
            _,out,rc=await invoke(client,cfg["LLM_MODEL"],messages(prompt,dict(任务=TASK,选项=FIELDS,
                文件={k:docs[k] for k in refs},**data)))
            save(dest/(key+".json"),dict(output=out,receipt=rc))
            return out
        direct=await call("direct",FINAL,"ABC")
        left=await call("read_A",NOTE,"A")
        seen=await call("read_BC_serial",NOTE,"BC",上游笔记=left)
        blind=await call("read_BC_blind",NOTE,"BC")
        critique=await call("self_check",NOTE,"ABC",原稿=direct)
        sr=await call("serial",FINAL,"ABC",核对笔记=[left,seen])
        iso=await call("isolated",FINAL,"ABC",核对笔记=[left,blind])
        self_=await call("self",FINAL,"ABC",原稿=direct,核对笔记=critique)
        result={r:assess(o,docs) for r,o in dict(direct=direct,serial=sr,isolated=iso,self=self_).items()}
        save(dest/"scored.json",result)
        print({r:s["whole"] for r,s in result.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path);p.add_argument("dest",type=Path)
    args=p.parse_args()
    asyncio.run(run(args.source,args.dest))
