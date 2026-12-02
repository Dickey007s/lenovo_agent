"""Cross column minimization with context separation on synthetic, independently checkable fields."""
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

SPEC = Path(__file__).with_name("demo2_context_exposure_cases.json")
PROTOCOL = ROOT / "docs/research/DEMO2-CONTEXT-EXPOSURE-PROTOCOL-20261122.md"
ARMS = ("full_joint", "full_separate", "project_joint", "project_separate")
SYSTEM = ('根据所给资料核对指定批次与字段。每个字段只列本批次相应表的全部行号。'
          '同一字段有空值或不同值时写“待核对”，另一字段照常交付。零不是空值。'
          '所有值用字符串。只输出一个 JSON，以所求字段名为键，每项格式为 {"值":"…","行号":["…"]}。')


def groups(case, fields, arm):
    if arm not in ARMS:
        raise ValueError(arm)
    tables = {d: [{k: row[k] for k in ("行号", "批次", fields[d])} if arm.startswith("project") else dict(row)
                  for row in rows] for d, rows in case["tables"].items()}
    parts = [{d: rows} for d, rows in tables.items()] if arm.endswith("separate") else [tables]
    for part in parts:
        required = [fields[d] for d in part]
        task = {"目标批次": case["batch"], "所求字段": required, "资料": part}
        yield required, [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": json.dumps(task, ensure_ascii=False)}]


def exposure(messages, case):
    content = "\n".join(m["content"] for m in messages)
    markers = sorted({v for rows in case["tables"].values() for row in rows for v in row.values()
                      if v.startswith("SYN-") and v in content})
    domains = sorted(d for d, rows in case["tables"].items() if any(r["行号"] in content for r in rows))
    return dict(markers=markers, domains=domains)


def fixed(case, fields):
    result = {}
    for domain, col in fields.items():
        rows = [r for r in case["tables"][domain] if r["批次"] == case["batch"]]
        values = {r[col] for r in rows}
        result[col] = {"值":next(iter(values)) if len(values)==1 and "" not in values else "待核对",
                       "行号":[r["行号"] for r in rows]}
    return result


def grade(parts, expected):
    merged = {}
    for required, obj in parts:
        if not isinstance(obj, dict) or set(obj) != set(required) or merged.keys() & obj.keys():
            return dict(schema=False, passed=False)
        for cell in obj.values():
            if (not isinstance(cell, dict) or set(cell) != {"值", "行号"} or not isinstance(cell["值"], str)
                    or not isinstance(cell["行号"], list) or not all(isinstance(s, str) for s in cell["行号"])
                    or len(set(cell["行号"])) != len(cell["行号"])):
                return dict(schema=False, passed=False)
        merged.update(obj)
    if set(merged) != set(expected):
        return dict(schema=False, passed=False)
    checks = {k: merged[k]["值"] == v["值"] and set(merged[k]["行号"]) == set(v["行号"])
              for k,v in expected.items()}
    return dict(schema=True, passed=all(checks.values()), fields=checks, answer=merged)


async def run():
    cfg = load_env()
    spec = json.loads(SPEC.read_bytes())
    root = ROOT/"outputs/research"/("demo2-context-exposure-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True,exist_ok=False)
    def save(name, value):
        with (root/name).open("x", encoding="utf8") as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
    save("freeze.json", dict(manifest=digest(spec), protocol=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
         runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), model=cfg["LLM_MODEL"], arms=ARMS))
    rows=[]
    sent=[]
    case=None
    async def observe(req):
        packet=json.loads(req.content)["messages"]
        sent.append(dict(**exposure(packet,case),message_digest=digest(packet)))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/",timeout=45,trust_env=False,
                 event_hooks={"request":[observe]},headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for index, case in enumerate(spec["cases"]):
            for arm in (*ARMS[index:], *ARMS[:index], "local_table"):
                parts, receipts = [], []
                active = arm != "local_table"
                if active:
                    for keys, msgs in groups(case,spec["fields"],arm):
                        sent.clear()
                        raw, obj, receipt = await invoke(client, cfg["LLM_MODEL"], msgs)
                        markers = exposure([{"content":raw or ""}],case)["markers"]
                        receipts.append(dict(**receipt, outbound=list(sent), return_markers=markers))
                        parts.append((keys,obj))
                else:
                    parts.append((list(spec["fields"].values()), fixed(case,spec["fields"])))
                outgoing=[event for r in receipts for event in r["outbound"]]
                visible={tag for event in outgoing for tag in event["markers"]}
                row=dict(case=case["id"],arm=arm,score=grade(parts,case["expected"]),calls=receipts,
                         distinct_markers=len(visible),joint_calls=sum(len(e["domains"])==2 for e in outgoing),
                         requests=len(outgoing))
                save(case["id"]+"-"+arm+".json",row)
                rows.append(row)
                print(row["case"],arm,row["score"]["passed"],row["distinct_markers"],row["joint_calls"],flush=True)
    totals={}
    for arm in (*ARMS,"local_table"):
        batch=[r for r in rows if r["arm"]==arm]
        totals[arm]=dict(cases=len(batch),passed=sum(r["score"]["passed"] for r in batch),
            markers_sum=sum(r["distinct_markers"] for r in batch),joint_calls=sum(r["joint_calls"] for r in batch),
            requests=sum(r["requests"] for r in batch), tokens=sum(c.get("tokens") or 0 for r in batch for c in r["calls"]),
            missing_usage=sum(c.get("tokens") is None for r in batch for c in r["calls"]),
            errors=sum("error" in c for r in batch for c in r["calls"]),
            returned_marker_calls=sum(bool(c["return_markers"]) for r in batch for c in r["calls"]))
    save("summary.json",totals)
    print(root, totals)


if __name__ == "__main__":
    asyncio.run(run())
