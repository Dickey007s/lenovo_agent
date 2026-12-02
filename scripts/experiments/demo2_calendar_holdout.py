"""Frozen as-of transfer probe. Limit claims to one public decision sequence."""
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import httpx

from . import demo2_equal_calls as design
from .demo2_review_quality import invoke
from services.api.app.config import get_settings

ROOT = Path(__file__).resolve().parents[2]
SPEC = Path(__file__).with_suffix(".json")
PROTOCOL = ROOT / "docs/research/DEMO2-CALENDAR-HOLDOUT-PROTOCOL-20261122.md"
ARMS = (*design.ARMS, "date_filtered")
WRITE = ('只在落款日的权限范围内填写台账。输出 JSON 字段“延期决议”“残奥会新开幕日”“延期后名称”，'
         '每格为 {"value":"值","refs":["编号"]}。决议填“评估中”或“已决定”，日期填 YYYY-MM-DD，'
         '名称填“沿用”或“更名”。尚不能确定的格统一填“待核对”。每格至少引一条当时可用、与该格直接相关的资料。')
READ = "按交付任务核对分给你的资料，区分对象、发布时间与决定。返回以资料编号注明依据的 JSON 笔记；不补猜。"


def material(spec, day, arm):
    body, annex = {}, {}
    for ref, src in spec["sources"].items():
        if arm == "date_filtered" and src["pub"] > day:
            continue
        (body if src["part"] == "body" else annex)[ref] = f'{src["pub"]}：{src["text"]}'
    return body, annex


def score(spec, day, out):
    gold = spec["cases"][day]
    fields = {}
    for name,(value, accepted) in gold.items():
        cell = out.get(name) if isinstance(out, dict) else None
        cell = cell if isinstance(cell, dict) else {}
        refs = cell.get("refs")
        ids = refs if isinstance(refs,list) and all(isinstance(r,str) for r in refs) else []
        future = [r for r in ids if r in spec["sources"] and spec["sources"][r]["pub"] > day]
        v = cell.get("value")
        fields[name] = dict(value_ok=v==value, refs_ok=bool(ids) and len(ids)==len(set(ids))
                            and set(ids)<=set(accepted) and not future, future=future,
                            guess=isinstance(v,str) and bool(v) and v!="待核对" and value=="待核对",
                            false_stop=v=="待核对" and value!="待核对",shape=set(cell)=={"value","refs"})
    shape = isinstance(out,dict) and set(out)==set(gold)
    return dict(deliverable=shape and all(f["shape"] and f["value_ok"] and f["refs_ok"] for f in fields.values()), fields=fields)


async def run():
    spec = json.loads(SPEC.read_bytes())
    cfg = get_settings()
    root = ROOT / "outputs/research" / ("demo2-calendar-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir()
    def save(name,obj):
        with (root/name).open("x",encoding="utf8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
    save("freeze.json",dict(spec=spec,model=cfg.llm_model,prompts=[WRITE,READ,design.CRITIQUE,design.REVISE],
         hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                 [SPEC,PROTOCOL,Path(__file__),Path(design.__file__)]}))
    rows = []
    async with httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/")+"/", headers={"Authorization":"Bearer "+cfg.llm_api_key},
                                timeout=60,trust_env=False) as client:
        async def call(msg):
            adapted = [{"role":"system","content":{design.FINAL:WRITE,design.READ:READ}[msg[0]["content"]]},*msg[1:]]
            return await invoke(client,cfg.llm_model,adapted)
        for i,day in enumerate(spec["cases"]):
            for arm in ARMS[i:]+ARMS[:i]:
                body,annex = material(spec,day,arm)
                out,rc,_ = await design.run_arm(call, "full_history" if arm=="date_filtered" else arm,
                    {"交接任务":spec["task"],"落款日":day},body,annex)
                row = dict(day=day,arm=arm,answer=out,score=score(spec,day,out),receipts=rc)
                save(f"{day}-{arm}.json",row)
                rows.append(row)
                print(day,arm,row["score"]["deliverable"],flush=True)
    save("summary.json",{arm:dict(pass_count=sum(r["score"]["deliverable"] for r in rows if r["arm"]==arm),
         calls=sum(len(r["receipts"]) for r in rows if r["arm"]==arm)) for arm in ARMS})
    print(root,flush=True)


if __name__=="__main__":
    asyncio.run(run())
