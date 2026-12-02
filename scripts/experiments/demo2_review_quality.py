"""Matched one-pass review of actual drafts; synthetic ledger inputs only."""
import asyncio
import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import httpx

from .demo2_route_quality_pilot import load_env
from .pilot_demo2_v2_live import PROMPT, expected, replication_inputs
from .replay_demo2_manifest_v2 import MANIFEST, ROOT, digest

REVIEW = "Check the draft against each source. Return the full final JSON, retaining correct claims and repairing errors."


def checks(result, truth):
    claims = result.get("claims") if isinstance(result, dict) else None
    valid = isinstance(claims, list) and all(isinstance(c, dict) for c in claims)
    valid = valid and all(isinstance(c.get("claim_id"), str) for c in claims)
    valid = valid and Counter(c["claim_id"] for c in claims) == Counter(truth.keys())
    out = {"structure": bool(valid)}
    for key, (amount, anchors) in truth.items():
        item = next((c for c in claims if c["claim_id"] == key), {}) if valid else {}
        out[key + ".value"] = type(item.get("value")) is int and item["value"] == amount
        cited = item.get("anchors")
        out[key + ".sources"] = isinstance(cited, list) and Counter(map(digest, cited)) == Counter(map(digest, anchors))
    return out


def fixed(case, tables):
    # Production-independent calculator for the fixture's two published operations.
    def cells(ref):
        table = tables[ref]
        return [dict(source_ref=ref, row=int(row), column=1, field=table["columns"][0], value=data[0])
                for row, data in table["rows"].items()]
    rule = cells(case["rule"])
    rows = cells(case["ledger"])
    threshold = rule[0]["value"]
    filtered = case["family"] == "strong_dependency"
    total = sum(r["value"] for r in rows if not filtered or r["value"] >= threshold)
    return {"claims": [dict(claim_id="minimum_amount", value=threshold, anchors=rule),
                       dict(claim_id="qualified_amount" if filtered else "total_amount",
                            value=total, anchors=rule + rows if filtered else rows)]}


async def invoke(client, model, messages):
    start = perf_counter()
    receipt = {"input_digest": digest(messages)}
    try:
        response = await client.post("chat/completions", json=dict(
            model=model, messages=messages, temperature=0, max_tokens=1100,
            thinking={"type": "disabled"}, response_format={"type": "json_object"}))
        response.raise_for_status()
        body = response.json()
        receipt["tokens"] = (body.get("usage") or {}).get("total_tokens")
        raw = body["choices"][0]["message"]["content"]
        try:
            parsed = json.loads(raw)
        except (TypeError, ValueError):
            parsed = None
        return raw, parsed, receipt
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        receipt["error"] = type(exc).__name__
        return None, None, receipt
    finally:
        receipt["elapsed_ms"] = round(1000*(perf_counter()-start))


async def run():
    m, gold, _ = replication_inputs(json.loads(MANIFEST.read_bytes()), {})
    cfg = load_env()
    rows = []
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                                 headers={"Authorization": "Bearer "+cfg["LLM_API_KEY"]}) as client:
        for rep in range(2):
            for i, case in enumerate(m["cases"]):
                truth = expected(case, m["sources"])
                assert {k: t[0] for k, t in truth.items()} == gold[case["id"]]
                tables = {k: m["sources"][k] for k in (case["rule"], case["ledger"])}
                problem = {"request": list(truth), "instruction": m["tasks"][case["family"]], "sources": tables}
                base = [{"role": "system", "content": PROMPT}, {"role": "user", "content": json.dumps(problem)}]
                raw, draft, receipt = await invoke(client, cfg["LLM_MODEL"], base)
                row = {"case": case["id"], "repeat": rep+1, "draft": checks(draft, truth), "call": receipt,
                       "draft_sha256": hashlib.sha256(raw.encode()).hexdigest() if isinstance(raw, str) else None,
                       "fixed": checks(fixed(case, tables), truth), "reviews": {}}
                if isinstance(raw, str):
                    for arm in (["self", "fresh"] if (rep+i)%2 == 0 else ["fresh", "self"]):
                        # Fresh review receives the identical draft as an external submission.
                        role = "assistant" if arm == "self" else "user"
                        _, result, cost = await invoke(client, cfg["LLM_MODEL"], base + [
                            {"role": role, "content": raw}, {"role": "user", "content": REVIEW}])
                        row["reviews"][arm] = {"checks": checks(result, truth), "call": cost}
                rows.append(row)
                print(rep+1, case["id"], all(row["draft"].values()),
                      {k: all(v["checks"].values()) for k, v in row["reviews"].items()}, flush=True)
    path = ROOT/"outputs/research"/("demo2-review-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as out:
        json.dump(dict(model=cfg["LLM_MODEL"], material_digest=digest(m), records=rows,
                       script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()), out, indent=2)
    print(path.name)


if __name__ == "__main__":
    asyncio.run(run())
