"""Same specificity question and source records across the three equal-call routes."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

import httpx

from .demo2_amendment_pairs import write
from .demo2_public_desk_handoff import DATES, PROMPT
from .demo2_public_desk_controls import QUESTION
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env


async def run(primary, controls, dest):
    dest.mkdir(exist_ok=False,parents=True)
    cfg = load_env()
    frozen = json.loads((controls/"freeze.json").read_bytes())
    if cfg["LLM_MODEL"]!=frozen["model"] or sha256((primary/"freeze.json").read_bytes()).hexdigest()!=frozen["primary_sha256"]:
        raise ValueError("primary materials or model changed")
    cases = json.loads((primary/"freeze.json").read_bytes())["cases"]
    write(dest/"freeze.json",dict(stage="post-control, no changes to question, material or gold",model=cfg["LLM_MODEL"],
          code_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
          controls_sha256=sha256((controls/"freeze.json").read_bytes()).hexdigest(),
          reusable_first_call="main uses the stored one-call answer; both split routes share the identical note reader"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def trial(i,d):
            materials = cases[d]["materials"]
            async def ask(keys,prev,role):
                msg = dict(material={k:materials[k] for k in keys},question=QUESTION, prior=prev,remit=role)
                _,out,rc = await invoke(client,cfg["LLM_MODEL"],[dict(role="system",content=PROMPT),
                                         dict(role="user",content=json.dumps(msg))])
                return out,rc
            saved = json.loads((controls/(d+".json")).read_bytes())
            read = "Extract relevant facts and source IDs from your assigned material, not a final verdict."
            # The isolated pair run concurrently; the note reader has identical input in the serial route.
            (note,c1),(independent,c2) = await asyncio.gather(ask(["note"],[],read),ask(["tape"],[],read))
            pending = ("main","serial","isolated")
            for arm in pending[i%3:]+pending[:i%3]:
                if arm=="main":
                    prior = saved["output"]
                    rev,c = await ask(materials,[prior],"Check the draft against both sources.")
                    notes, calls = [prior,rev],[saved["receipt"],c]
                elif arm=="serial":
                    second,c = await ask(["tape"],[note],read)
                    notes,calls = [note,second],[c1,c]
                else:
                    notes,calls = [note,independent],[c1,c2]
                out,c = await ask(materials,notes,"Return final judgments for both types.")
                write(dest/f"{d}-{arm}.json",dict(out=out,calls=calls+[c],notes=notes))
        for i in (0,2):
            await asyncio.gather(*(trial(j,DATES[j]) for j in (i,i+1)))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ("primary","controls","new_folder"):
        cli.add_argument(k,type=Path)
    args=cli.parse_args()
    asyncio.run(run(args.primary,args.controls,args.new_folder))
