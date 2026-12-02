"""One frozen accepted summary, three equal-call routes; test writing, not retrieval."""
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_equal_calls import ARMS, FINAL, READ, run_arm
from .demo2_review_quality import invoke
from services.api.app.config import get_settings

ROOT = Path(__file__).resolve().parents[2]
ACCEPTED = ROOT / "outputs/research/demo2-delivery-replay-20261121T194954504219Z/grouped-split.json"
WRITE = ('使用任务和来源，提交秘书可直接读的周会摘要，限于所问内容。返回 JSON 对象，'
         '仅含“到岗日期”“必要工作经验”“期末余额”三个键，各为 {"内容":"完整结论","依据":["资料行编号"]}。'
         '只引用支持本项结论的行。资料不足就标出缺项，不能编造。')
EXTRACT = '只读分给你的材料，按原行编号记下可用于所问字段的事实、条件及缺项。返回 JSON 笔记，不补猜。'


async def main():
    path = ROOT / "outputs/research" / ("demo2-summary-equal-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    path.mkdir()
    def save(name, obj):
        with (path / name).open("x", encoding="utf8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
    task = json.loads(ACCEPTED.read_bytes())["result"]["todos"][0]["instruction"]
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8048/v1/harness/workspace/files/",trust_env=False) as ws:
        async def preview(ref):
            r = await ws.get(ref)
            r.raise_for_status()
            return r.json()
        dates, jd, ledger = [await preview(ref) for ref in
            ("forte-48f4a8c4d30d94e7","forte-0523e4b92cdfcece","forte-8691e8a3837debd3")]
    def excerpt(doc, no, indexes):
        cells = next(r["values"] for r in doc["rows"] if r["row_number"] == no)
        return doc["display_label"] + "：" + "；".join(doc["columns"][i]+"="+str(cells[i]) for i in indexes)
    # No emergency contacts, personal access notes, other employees or complete tables.
    body = {"人14":excerpt(dates,14,(0,1)), **{
        f"岗{i}":jd["display_label"]+"："+jd["text"].splitlines()[i-1] for i in (7,8,9)}}
    annex = {f"账{i}":excerpt(ledger,i,(0,1,9)) for i in (2,3,20)}
    cfg = get_settings()
    save("freeze.json", {"task":task,"accepted_sha":hashlib.sha256(ACCEPTED.read_bytes()).hexdigest(),
         "sources":[body,annex],"model":cfg.llm_model,"order":ARMS,"prompts":[EXTRACT,WRITE],
         "script_sha":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
         "audit":"每一路各取一次。按旧四事实判分表的前三项检查。必须有正确值、必须保留的条件及正确行：人14、岗8、账3。另记额外事实，目标外扩展不是加分。三栏同交；不比较速度，不测试检索或线上调度。"})
    async with httpx.AsyncClient(base_url=cfg.llm_base_url.rstrip("/")+"/",timeout=60,trust_env=False,
                                headers={"Authorization":"Bearer "+cfg.llm_api_key}) as client:
        async def call(msg):
            adapted = [{"role":"system","content":{FINAL:WRITE,READ:EXTRACT}[msg[0]["content"]]},*msg[1:]]
            return await invoke(client,cfg.llm_model,adapted)
        for arm in ARMS:
            out, receipts, _ = await run_arm(call,arm,{"交付指令":task},body,annex)
            save(arm+".json",{"answer":out,"receipts":receipts})
            print(arm,len(receipts),path,flush=True)


if __name__ == "__main__":
    asyncio.run(main())
