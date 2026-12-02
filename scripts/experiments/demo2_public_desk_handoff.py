"""Read-only historical reconciliation. Freeze source records and grader before model calls."""
import argparse
import asyncio
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from lxml import html
import httpx

from .demo2_amendment_pairs import write
from .demo2_evidence_partition import propose
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env


# First scheduled Q3 decision in each year. Unit: one dated handoff, no repeated variants.
DATES = ("20220727", "20230726", "20240731", "20250730")
ARMS = ("main", "serial", "isolated", "cards")
FIELDS = dict(effective="directive effective date, YYYY-MM-DD", cap="daily per-counterparty limit in integer USD",
              amount="actual total accepted in integer USD", counterparties="number of accepted counterparties",
              compliance="From the reported aggregate figures alone, must all individual awards have stayed "
              "within that limit? Choose necessarily_within, necessarily_breached, or undetermined. "
              "Do not assume the limit was enforced. Each accepted counterparty belongs to exactly one reported type.")
REFS = dict(effective=["note"], cap=["note"], amount=["tape"], counterparties=["tape"], compliance=["note","tape"])
PROMPT = ("Reconcile the historical first-effective-day overnight REVERSE repo handoff, not the repo auction. "
          "Only use the supplied material. No actions. Return only requested fields as JSON: "
          "each field is an object {value: requested scalar, refs: unique minimal source IDs}. "
          "Cite the directive for what was authorized, the results for what occurred. "
          "Do not equate a policy limit with an observed transaction.")


def packet(date):
    note_url = f"https://www.federalreserve.gov/newsevents/pressreleases/monetary{date}a1.htm"
    def fetch(url):
        return subprocess.check_output(["curl.exe", "-fsSL", "--max-time", "35", "--retry", "2", url])
    raw = fetch(note_url)
    page = html.fromstring(raw.decode("utf-8"))
    lines = [" ".join(unicodedata.normalize("NFKC", e.text_content()).replace("‐", "-").split())
             for e in page.xpath("//p|//li[not(.//li)]")]
    # Several HTML templates wrap the same paragraph in list elements. Keep only the exact directive heading.
    date_pat = r'Effective ([A-Z][a-z]+ \d{1,2}, 20\d{2}), the Federal Open Market Committee directs the Desk'
    dates = set(m.group(1) for line in lines for m in re.finditer(date_pat, line))
    if len(dates) != 1:
        raise ValueError(f"{date}: ambiguous effective date")
    dt = datetime.strptime(dates.pop(), "%B %d, %Y")
    chosen = list(dict.fromkeys(s for s in lines if s.startswith("Conduct ") and
                                ("repurchase agreement operations" in s or "repurchase agreements" in s)))
    note = {"heading": next(s for s in lines if re.match(r'^["“]?Effective ', s)), "instructions": chosen}
    day = dt.strftime("%m/%d/%Y")
    tape_url = f"https://markets.newyorkfed.org/api/rp/results/search.json?startDate={day}&endDate={day}"
    tape_raw = fetch(tape_url)
    tape = json.loads(tape_raw)["repo"]["operations"]
    materials = dict(note=note, tape=tape)
    return dict(urls=[note_url,tape_url], source_sha256=[sha256(r).hexdigest() for r in (raw,tape_raw)],
                materials=materials, gold=gold(materials, dt.strftime("%Y-%m-%d")))


def bounds(groups, n, cap):
    # Integer dollars, strictly positive awards; no distributional assumption within a type.
    if any(type(g) is not int or g < 0 for g in groups) or type(n) is not int or type(cap) is not int or cap <= 0:
        raise ValueError("invalid units")
    groups = [g for g in groups if g]
    if not groups or not len(groups) <= n <= sum(groups):
        raise ValueError("inconsistent type totals or number of positive accounts")
    can_all_fit = sum((g+cap-1)//cap for g in groups) <= n
    max_possible = min(max(groups), sum(groups)-n+1)
    return ("necessarily_breached" if not can_all_fit else
            "necessarily_within" if max_possible <= cap else "undetermined")


def gold(materials, day):
    cap_hits = re.findall(r'per-counterparty limit of \$([0-9]+) billion', " ".join(materials["note"]["instructions"]))
    if len(cap_hits) != 1:
        raise ValueError("cap not uniquely parsed from note")
    op, = [x for x in materials["tape"] if x["operationType"]=="Reverse Repo" and x["term"]=="Overnight"
           and x["operationDate"]==day and x["auctionStatus"]=="Results"]
    groups = [x["amtAccepted"] for x in op["propositions"]]
    if len({p["counterpartyType"] for p in op["propositions"]}) != len(groups) or sum(groups) != op["totalAmtAccepted"]:
        raise ValueError("category coverage mismatch")
    cap = int(cap_hits[0])*10**9
    return dict(effective=day, cap=cap, amount=sum(groups), counterparties=op["acceptedCpty"],
                compliance=bounds(groups, op["acceptedCpty"], cap))


def score(out, truth):
    cells = out if isinstance(out, dict) else {}
    flags = {}
    for k, v in truth.items():
        cell = cells.get(k)
        cell = cell if isinstance(cell, dict) else {}
        value = cell.get("value")
        value_ok = type(value) is type(v) and value == v
        refs = cell.get("refs")
        refs_ok = isinstance(refs,list) and all(isinstance(s,str) for s in refs) and sorted(refs)==sorted(REFS[k])
        flags[k] = dict(value=value_ok, refs=refs_ok, shape=set(cell)=={"value","refs"})
    verdict = cells.get("compliance")
    asserted = verdict.get("value") if isinstance(verdict,dict) else None
    return dict(passed=set(cells)==set(truth) and all(all(s.values()) for s in flags.values()), fields=flags,
                false_clearance=asserted=="necessarily_within" and truth["compliance"]!="necessarily_within")


def jobs(materials):
    lengths = {k:len(json.dumps(v,ensure_ascii=False).encode()) for k,v in materials.items()}
    plan = propose({k:r for k,r in REFS.items() if k!="compliance"}, lengths, context_cap=max(lengths.values()))
    if plan["status"] != "candidate_only":
        raise ValueError("cannot create declared pair")
    return sorted(plan["jobs"],key=lambda j:j["sources"])


async def run(folder):
    folder.mkdir(exist_ok=False, parents=True)
    cfg = load_env()
    cases = {d:packet(d) for d in DATES}
    write(folder/"freeze.json", dict(sample="first Q3 scheduled decision of 2022-25", cases=cases, fields=FIELDS,
          refs=REFS, prompt=PROMPT, model=cfg["LLM_MODEL"],
          sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),
                  Path(__file__).with_name("demo2_evidence_partition.py"),Path(__file__).with_name("demo2_review_quality.py"))},
          order={d:ARMS[i:]+ARMS[:i] for i,d in enumerate(DATES)}))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def trial(i, date):
            m = cases[date]["materials"]
            packets = jobs(m)
            for arm in ARMS[i:]+ARMS[:i]:
                calls = []
                async def ask(source_ids, keys, context, role):
                    msg = {"material": {s:m[s] for s in source_ids}, "fields": {k:FIELDS[k] for k in keys},
                           "role":role, "previous":context}
                    _, out, rc = await invoke(client,cfg["LLM_MODEL"],[dict(role="system",content=PROMPT),
                                              dict(role="user",content=json.dumps(msg,ensure_ascii=False))])
                    return out, dict(role=role, **rc)
                if arm=="main":
                    draft,c = await ask(m,FIELDS,[],"draft"); calls.append(c)
                    rev,c = await ask(m,FIELDS,[draft],"check and revise draft"); calls.append(c)
                    notes = [draft,rev]
                elif arm in ("serial","isolated"):
                    async def read(job, previous):
                        return await ask(job["sources"],job["fields"],previous,"read assigned fields")
                    if arm=="serial":
                        a,ca = await read(packets[0],[])
                        b,cb = await read(packets[1],[a])
                    else:
                        (a,ca),(b,cb) = await asyncio.gather(*(read(j,[]) for j in packets))
                    calls.extend([ca,cb]); notes = [a,b]
                else:
                    notes = []
                # All final writers get the same labeled packets, raw source records and join question.
                final,c = await ask(m,FIELDS,{"assignments":packets,"working_notes":notes},"final reconciliation")
                calls.append(c)
                write(folder/f"{date}-{arm}.json",dict(date=date,arm=arm,calls=calls,notes=notes,out=final,
                      score=score(final,cases[date]["gold"])))
        for i in range(0,len(DATES),2):
            await asyncio.gather(*(trial(j,DATES[j]) for j in range(i,min(i+2,len(DATES)))))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("new_folder",type=Path)
    asyncio.run(run(cli.parse_args().new_folder))
