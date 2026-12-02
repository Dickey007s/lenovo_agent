"""Separate, one-pass information ablation. Preserve the original frozen trial."""
import argparse
import asyncio
import json
from hashlib import sha256
from pathlib import Path

import httpx

from .demo2_notice_transfer import CASES, FORMAT, load_env, messages, save, invoke, score


async def collect(parent, dest):
    original=json.loads((parent/"freeze.json").read_bytes())
    cfg=load_env()
    if original["cases_sha"]!=sha256(CASES.read_bytes()).hexdigest() or original["model"]!=cfg["LLM_MODEL"]:
        raise ValueError("material/model mismatch")
    dest.mkdir(parents=True,exist_ok=False)
    save(dest/"freeze.json",dict(parent=sha256((parent/"freeze.json").read_bytes()).hexdigest(),
        model=original["model"], code_sha=sha256(Path(__file__).read_bytes()).hexdigest(),
        change="omit only the generated date-card key; same sources, format, model, project order; separate diagnostic run"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=55,trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for c in json.loads(CASES.read_bytes()):
            packet={"项目":c["project"],"交付字段":["提交截止","开启",c["extra"]],"公告材料摘要":c["sources"]}
            _,out,rc=await invoke(client,cfg["LLM_MODEL"],messages(FORMAT,packet))
            save(dest/(c["id"]+".json"),dict(project=c["id"],out=out,receipt=rc,score=score(out,c)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("original",type=Path)
    p.add_argument("dest",type=Path)
    args=p.parse_args()
    asyncio.run(collect(args.original,args.dest))
