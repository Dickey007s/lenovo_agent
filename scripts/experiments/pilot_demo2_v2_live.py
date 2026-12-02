"""Bounded live pilot on the frozen v2 fixtures. Run as a module."""
import argparse
import asyncio
import json
import sqlite3
import time
from collections import Counter
from datetime import datetime, timezone

import httpx

from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import GOLD, MANIFEST, ROOT, ROUTES, digest, ledger_anchors, rule_anchor


def expected(case, sources):
    rule = rule_anchor(case, sources)
    ledger = ledger_anchors(case, sources)
    dependent = case["family"] == "strong_dependency"
    with sqlite3.connect(":memory:") as db:
        db.execute("create table ledger(amount integer)")
        db.executemany("insert into ledger values (?)", [(a["value"],) for a in ledger])
        query = "select sum(amount) from ledger" + (" where amount >= ?" if dependent else "")
        total = db.execute(query, (rule["value"],) if dependent else ()).fetchone()[0]
    return {"minimum_amount": (rule["value"], [rule]),
            ("qualified_amount" if dependent else "total_amount"): (total, ([rule] if dependent else []) + ledger)}


PROMPT = """Return only JSON {"claims":[{"claim_id":"...", "value":integer,
"anchors":[{"source_ref":"...", "row":integer, "column":1, "field":"...", "value":integer}]}]}.
Use the claim IDs requested. Cite the rule cell for minimum_amount. For total_amount cite every ledger
cell examined. For qualified_amount cite every ledger cell examined plus the rule cell from the handoff
or input. One anchor per cell; no other keys or claims. Columns are one-based."""


async def attempt(client, model, manifest, case, route, truth):
    calls, started = [], time.perf_counter()
    dep = case["family"] == "strong_dependency"
    rule, ledger = case["rule"], case["ledger"]
    amount = "qualified_amount" if dep else "total_amount"
    sources = manifest["sources"]

    async def ask(ids, refs, handoff=None):
        receipt = {"requested": ids, "input_refs": refs, "handoff_sha256": digest(handoff) if handoff else None}
        calls.append(receipt)
        prompt = {"request": ids, "sources": {k: sources[k] for k in refs}}
        if amount in ids:
            prompt["operation"] = "sum where amount >= minimum_amount" if dep else "sum all amounts"
        if handoff is not None:
            prompt["handoff"] = handoff
        response = await client.post("chat/completions", json={
            "model": model, "temperature": 0, "max_tokens": 1100, "thinking": {"type": "disabled"},
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": PROMPT},
                         {"role": "user", "content": json.dumps(prompt)}]})
        response.raise_for_status()
        body = response.json()
        receipt["tokens"] = (body.get("usage") or {}).get("total_tokens")
        claims = json.loads(body["choices"][0]["message"]["content"])["claims"]
        if not isinstance(claims, list) or Counter(c["claim_id"] for c in claims) != Counter(ids):
            raise ValueError("invalid claims")
        for c in claims:
            if type(c.get("value")) is not int or not isinstance(c.get("anchors"), list):
                raise ValueError("invalid values")
        receipt["output_sha256"] = digest(claims)
        return claims

    try:
        if route == ROUTES[0]:
            claims = await ask(["minimum_amount", amount], [rule, ledger])
        elif route == ROUTES[2] and not dep:
            parts = await asyncio.gather(ask(["minimum_amount"], [rule]), ask([amount], [ledger]),
                                         return_exceptions=True)
            for part in parts:
                if isinstance(part, Exception):
                    raise part
            claims = parts[0] + parts[1]
        else:
            first = await ask(["minimum_amount"], [rule])
            claims = first + await ask([amount], [ledger], first if dep else None)
        checks = {c["claim_id"]: {"value": c["value"] == truth[c["claim_id"]][0],
                  "anchors": Counter(map(digest, c["anchors"])) == Counter(map(digest, truth[c["claim_id"]][1]))}
                  for c in claims}
        outcome = {"checks": checks, "passed": all(all(c.values()) for c in checks.values())}
    except (ValueError, KeyError, TypeError, IndexError, httpx.HTTPError) as exc:
        outcome = {"passed": False, "error": type(exc).__name__}
        if isinstance(exc, httpx.HTTPStatusError):
            outcome["http_status"] = exc.response.status_code
    return dict(case=case["id"], route=route, calls=calls,
                elapsed_ms=round((time.perf_counter()-started)*1000), **outcome)


def replication_inputs(m, gold):
    spec = json.loads(MANIFEST.with_name("demo2_v2_replication.json").read_bytes())
    m = dict(m, manifest_id=spec["id"], sources={}, cases=[])
    gold = {}
    for x in spec["materials"]:
        key = x["id"]
        rule, ledger = "rule_" + key, "ledger_" + key
        m["sources"][rule] = {"columns": ["minimum_amount"], "rows": {"2": [x["minimum"]]}}
        m["sources"][ledger] = {"columns": ["amount"], "rows": {
            str(i): [v] for i, v in enumerate(x["amounts"], start=5)}}
        for prefix, family, field in [("independent", "disjoint_sources", "total"),
                                      ("dependent", "strong_dependency", "qualified")]:
            case_id = prefix + "_" + key
            m["cases"].append(dict(id=case_id, family=family, rule=rule, ledger=ledger))
            gold[case_id] = {"minimum_amount": x["minimum"], field + "_amount": x[field]}
    return m, gold, spec["repeats"]


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replication", action="store_true", help="Two fresh ledgers; rotate route order across three repeats.")
    replicate = parser.parse_args().replication
    m = json.loads(MANIFEST.read_bytes())
    gold = json.loads(GOLD.read_bytes())["cases"]
    repeats = 1
    if replicate:
        m, gold, repeats = replication_inputs(m, gold)
    cfg = load_env()
    model = cfg["LLM_MODEL"]
    rows = []
    truth = {c["id"]: expected(c, m["sources"]) for c in m["cases"]}
    if {i: {k: v[0] for k, v in pairs.items()} for i, pairs in truth.items()} != gold:
        raise ValueError("SQL cross-check disagrees with candidate labels")
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                                 headers={"Authorization": "Bearer "+cfg["LLM_API_KEY"]}) as client:
        for repeat in range(repeats):
            for i, case in enumerate(m["cases"]):
                offset = (i + repeat) % len(ROUTES)
                for route in ROUTES[offset:] + ROUTES[:offset]:
                    rows.append(dict(repeat=repeat+1, **await attempt(client, model, m, case, route, truth[case["id"]])))
                    print(repeat+1, case["id"], route, rows[-1]["passed"], rows[-1]["elapsed_ms"], flush=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = ROOT / "outputs/research" / f"demo2-v2-live-{timestamp}.json"
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8") as output:
        json.dump(dict(manifest_digest=digest(m), model=model, sql_crosscheck_cases=len(truth),
                       manifest_id=m["manifest_id"], repeats=repeats, attempts=rows), output, indent=2)
    print(path.name)


if __name__ == "__main__":
    asyncio.run(main())
