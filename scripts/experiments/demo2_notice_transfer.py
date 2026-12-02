"""Whole-project transfer on dated, paraphrased public notices. No product actions."""
import argparse
import asyncio
import json
import re
from hashlib import sha256
from pathlib import Path

import httpx

from .demo2_equal_calls import messages
from .demo2_long_document import save
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env

CASES = Path(__file__).with_name("demo2_notice_transfer_cases.json")
TIME = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日(\d{1,2})时(\d{1,2})分")
FORMAT = "只用所给历史材料摘要填交接表。返回 JSON 对象，顶层直接用请求的三个栏目名。每栏为{\"值\":\"字符串\",\"据\":[\"段号\"]}。时间用 YYYY-MM-DD HH:MM；会议室只填房间号，限价以元、工期以日历天只填数，图纸填原版或新版。未给出填待核且据为空。确定值仅引足以支持它的有效材料，不引被取代旧值。不可把提交时间推成开启时间。"


def indicators(c):
    """High precision path: one timestamp, an explicit field and a non-obsolete clause."""
    cards = {}
    for field in ("提交截止", "开启"):
        found = []
        for ref, src in c["sources"].items():
            for clause in re.split("[。；]", src):
                times = TIME.findall(clause)
                if (field in clause and len(times) == 1 and not re.search("原定|原提交|原.*?为", clause)
                        and re.search("现|新|保持不变|调整为", clause)):
                    y, m, d, h, minute = map(int, times[0])
                    found.append((f"{y:04}-{m:02}-{d:02} {h:02}:{minute:02}", ref))
        if len(found) == 1:
            val, ref = found[0]
            cards[field] = {"值":val, "据":[ref]}
    return cards


def decide(c, cards):
    # Scope or replacement language is only relevant to fields not settled by a card.
    return [f for f in ("提交截止", "开启", c["extra"]) if f not in cards and any(
        f in s and re.search("原版|废止|顺延|不变", s) for s in c["sources"].values())]


def score(out, c):
    fields = c["gold"]
    rows = []
    schema = isinstance(out, dict) and set(out) == set(fields)
    for field, (truth, *refs) in fields.items():
        cell = out.get(field) if isinstance(out, dict) else None
        form = (isinstance(cell, dict) and set(cell) == {"值","据"} and isinstance(cell["值"], str)
                and isinstance(cell["据"], list) and all(isinstance(r,str) and r in c["sources"] for r in cell["据"])
                and len(cell["据"]) == len(set(cell["据"])))
        val = cell["值"] if form else None
        rows.append(dict(field=field, form=form, value_ok=form and val==truth,
                         refs_ok=form and set(cell["据"])==set(refs),
                         unsupported=form and truth=="待核" and val!="待核",
                         false_stop=form and truth!="待核" and val=="待核"))
    return dict(whole=schema and all(r["value_ok"] and r["refs_ok"] for r in rows), cells=rows)


async def run(folder):
    cfg=load_env()
    cases=json.loads(CASES.read_bytes())
    folder.mkdir(parents=True,exist_ok=False)
    plans={}
    for c in cases:
        cards=indicators(c)
        plans[c["id"]]=dict(cards=cards,review=decide(c,cards))
    save(folder/"freeze.json",dict(model=cfg["LLM_MODEL"], cases_sha=sha256(CASES.read_bytes()).hexdigest(),
        code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),plans=plans,
        primary="whole first delivery: all values and supporting paragraph ids",
        endpoints=["false stop","unsupported definite","tokens","calls"],unit="one public project",
        inclusion="all five successfully opened official notices in search; manually abridged before any model results",
        policy="draft with fixed cards; for marked fields only patch from source-only reader; identical patch mask diagnostic for self",
        failed="fail affected route, retain in denominator; no repair or rerandomization"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=55,trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for i,c in enumerate(cases):
            p=plans[c["id"]]
            packet={"项目":c["project"],"交付字段":["提交截止","开启",c["extra"]],"公告材料摘要":c["sources"],
                    "程序定位的日期线索（核对正文后决定）":p["cards"]}
            base=messages(FORMAT,packet)
            outputs={}; receipts={}
            _,draft,rc=await invoke(client,cfg["LLM_MODEL"],base)
            outputs["draft"]=draft;receipts["draft"]=rc
            prompt={"role":"user","content":"核对各个字段和相应段号，独立检查不应推知的值，并交完整最终表。"}
            for arm in (("serial","blind") if i%2==0 else ("blind","serial")):
                history=([{"role":"assistant","content":json.dumps(draft,ensure_ascii=False)}] if arm=="serial" else [])
                _,out,rc=await invoke(client,cfg["LLM_MODEL"],base+history+[prompt])
                outputs[arm]=out;receipts[arm]=rc
            for arm in ("serial","blind"):
                if not p["review"]:
                    outputs["patch_"+arm]=draft
                elif (isinstance(draft,dict) and isinstance(outputs[arm],dict)
                      and all(f in outputs[arm] for f in p["review"])):
                    outputs["patch_"+arm]={**draft,**{f:outputs[arm][f] for f in p["review"]}}
                else:
                    outputs["patch_"+arm]=None
            scores={r:score(out,c) for r,out in outputs.items()}
            save(folder/(c["id"]+".json"),dict(project=c["id"], outputs=outputs,receipts=receipts,scores=scores))
            print(c["id"],p["review"],{r:s["whole"] for r,s in scores.items()},flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("new_folder",type=Path)
    asyncio.run(run(parser.parse_args().new_folder))
