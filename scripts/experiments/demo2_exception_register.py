"""Freeze synthetic meeting variants, then compare three equal-call routes on usable handoffs."""
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_equal_calls import ARMS, CRITIQUE, REVISE, run_arm
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

MANIFEST = Path(__file__).with_suffix(".json")
FINAL = ('输出 JSON {"rows":[{"id":"原文括号内编号","status":"生效或待确认","refs":["来源编号"]}]}。'
         '仅列当前所需条目，每个编号最多一次。排除已撤回及不属本次的条目。'
         '每行只附两份依据：提出该条的原始记录、本次终签单 D0。')
READ = '只读所给资料，按适用对象、批准状态、撤回范围作简短结构化核对笔记 JSON；不能确定的保留给汇总人。'


def grade(out, meeting, variant):
    local = meeting["local"]
    gold = {k: ("待确认" if k in meeting["pending"] else "生效")
            for k in local if k not in variant["withdrawn"]}
    rows = out.get("rows") if isinstance(out, dict) else None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and
            isinstance(r.get("id"), str) and isinstance(r.get("status"), str) for r in rows):
        return {"usable": False, "semantic": False, "readable": False}
    ids = [r["id"] for r in rows]
    missing = sorted(set(gold) - set(ids))
    extra = sorted(set(ids) - set(gold))
    wrong = [r["id"] for r in rows if r["id"] in gold and gold[r["id"]] != r["status"]]
    bad_refs = [r["id"] for r in rows if r["id"] in gold and not (
        isinstance(r.get("refs"), list) and all(isinstance(s, str) for s in r["refs"])
        and sorted(r["refs"]) == sorted([local[r["id"]], "D0"]))]
    schema = set(out) == {"rows"} and all(set(r) == {"id","status","refs"} for r in rows)
    semantic = not (missing or extra or wrong or len(set(ids)) != len(ids))
    return dict(readable=True, semantic=semantic, usable=semantic and not bad_refs and schema,
                missing=missing, extra=extra, revived=sorted(set(extra) & set(variant["withdrawn"])),
                wrong_status=wrong, wrong_evidence=bad_refs)


async def run():
    spec = json.loads(MANIFEST.read_bytes())
    cfg = load_env()
    root = ROOT/"outputs/research"/("demo2-register-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True, exist_ok=False)
    def write(name, obj):
        with (root/name).open("x", encoding="utf8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
    write("freeze.json", dict(manifest=spec, digest=digest(spec), model=cfg["LLM_MODEL"],
        scripts=digest([Path(__file__).read_text(encoding="utf8"), Path(__file__).with_name("demo2_equal_calls.py").read_text(encoding="utf8")]),
        prompts=[FINAL,READ,CRITIQUE,REVISE], primary="usable", secondary="semantic",
        unit="one confirmed todo per meeting version; paired versions not independent"))
    results=[]
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]},timeout=60) as client:
        async def call(msg):
            return await invoke(client,cfg["LLM_MODEL"],msg)
        for i,m in enumerate(spec["meetings"]):
            for j,v in enumerate(m["variants"]):
                shift=(2*i+j)%3
                for arm in ARMS[shift:]+ARMS[:shift]:
                    left,right=m["groups"]
                    out,receipts,_=await run_arm(call,arm,{"task":m["todo"],"format":FINAL},
                        left,{**right,"D0":v["notice"]},final_prompt=FINAL,reader_prompt=READ)
                    row=dict(meeting=m["id"],variant=j+1,arm=arm,calls=receipts,
                        output=out,score=grade(out,m,v))
                    results.append(row)
                    write(f"{m['id']}-{j+1}-{arm}.json",row)
                    print(m["id"],j+1,arm,row["score"],flush=True)
    write("results.json",results)
    print(root,flush=True)


if __name__ == "__main__":
    asyncio.run(run())
