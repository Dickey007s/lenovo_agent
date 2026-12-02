"""Post-primary natural specificity control. Reuses published totals, never creates fake transactions."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path

import httpx

from .demo2_amendment_pairs import write
from .demo2_public_desk_handoff import DATES, PROMPT
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env


def identified_interval(groups, n, target):
    """Sharp range of the largest award to one member of target (positive integer dollars)."""
    if target not in groups or any(type(g) is not int or g < 0 for g in groups.values()):
        raise ValueError("invalid type margins")
    count = sum(g>0 for g in groups.values())
    total = sum(groups.values())
    if type(n) is not int or not 0 < count <= n <= total:
        raise ValueError("inconsistent account count")
    g = groups[target]
    if not g:
        return (0,0)
    most_accounts = min(g, n-(count-1))
    return (int((g+most_accounts-1)//most_accounts), min(g,total-n+1))


def prepare(case):
    m, truth = case["materials"], case["gold"]
    op, = [r for r in m["tape"] if r["operationType"]=="Reverse Repo" and r["term"]=="Overnight"
           and r["operationDate"]==truth["effective"] and r["auctionStatus"]=="Results"]
    totals = {p["counterpartyType"]:p["amtAccepted"] for p in op["propositions"]}
    labels = {}
    for key in ("gse","mmf"):
        lo,hi = identified_interval(totals,op["acceptedCpty"],key)
        labels[key] = dict(lo=lo,hi=hi,status="necessarily_within" if hi<=truth["cap"] else
                           "necessarily_breached" if lo>truth["cap"] else "undetermined")
    return labels


QUESTION = ("For each of the reported counterparty types gse and mmf separately, do the figures alone establish "
            "that every single accepted counterparty of that type stayed within the directive's daily limit? "
            "Each counterparty belongs to just one type. Amounts are nonnegative. Do not presume enforcement. "
            "For each type return {value: necessarily_within, necessarily_breached or undetermined, "
            "refs: minimal array of source IDs}.")


async def run(primary, dest):
    dest.mkdir(exist_ok=False,parents=True)
    cfg = load_env()
    cases = json.loads((primary/"freeze.json").read_bytes())["cases"]
    truth = {d:prepare(cases[d]) for d in DATES}
    write(dest/"freeze.json",dict(stage="post-primary specificity control", dates=DATES, truth=truth, prompt=QUESTION,
          model=cfg["LLM_MODEL"], code_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
          primary_sha256=sha256((primary/"freeze.json").read_bytes()).hexdigest()))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def trial(d):
            _,out,rc = await invoke(client,cfg["LLM_MODEL"],[dict(role="system",content=PROMPT),
                        dict(role="user",content=json.dumps(dict(material=cases[d]["materials"],question=QUESTION)))])
            write(dest/(d+".json"),dict(output=out,receipt=rc))
        for i in (0,2):
            await asyncio.gather(*(trial(d) for d in DATES[i:i+2]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("primary",type=Path)
    cli.add_argument("new_folder",type=Path)
    args = cli.parse_args()
    asyncio.run(run(args.primary,args.new_folder))
