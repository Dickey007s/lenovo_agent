"""Prospective, label-only route assignment, with same-input controls and a frozen answer key."""
import argparse
import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_equal_calls import ARMS, CRITIQUE, REVISE, run_arm
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

FIXTURE = Path(__file__).with_name("fixtures") / "demo2_iesg_route.json"
PROTOCOL = ROOT / "docs/research/DEMO2-AGENDA-PREFLIGHT-PROTOCOL-20261122.md"
FINAL = ('只根据会议材料填写全部栏目。返回 JSON {"items":{"原字段名":{"value":"选项原文","refs":["行号"]}}}。'
         '每栏列出足以支持该栏的最小来源集合。不要引用无关或仅供背景的行，不把计划当成已执行。')
READ = "只读该期会议记录，逐议题整理与所问栏目有关的条件、状态和来源行号。返回结构化 JSON 笔记，不猜缺项。"


def predict(labels, index):
    packets = {}
    for field in labels:
        tags = re.findall(r"【([^【】]+)】", field)
        if not tags or any(topic not in index for topic in tags):
            return {"route": "full_history", "reason": "unknown_topic", "field_packets": packets}
        packets[field] = sorted(set().union(*(index[t] for t in tags)))
    if not packets or any(not p for p in packets.values()) or len(set().union(*packets.values())) <= 1:
        route, reason = "full_history", "one_or_unknown_packet"
    elif any(len(p) > 1 for p in packets.values()):
        route, reason = "serial", "joint_field"
    else:
        route, reason = "isolated", "separate_fields"
    return dict(route=route, reason=reason, field_packets=packets)


def score(task, answer):
    cells = answer.get("items") if isinstance(answer, dict) else None
    shape = isinstance(cells, dict) and set(cells) == set(task["fields"])
    values, refs, structures = {}, {}, {}
    for (key, options), (choice, required) in zip(task["fields"].items(), task["gold"], strict=True):
        c = cells.get(key) if isinstance(cells, dict) else None
        c = c if isinstance(c, dict) else {}
        cites = c.get("refs")
        values[key] = c.get("value") == options[choice]
        refs[key] = isinstance(cites, list) and all(isinstance(v, str) for v in cites) and sorted(cites) == sorted(required)
        structures[key] = set(c) == {"refs", "value"}
    return dict(passed=shape and all(structures.values()) and all(values.values()) and all(refs.values()),
                exact_fields=shape, values=values, refs=refs, cell_shape=structures)


def write(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def schedule(tasks, choices):
    selected = [(t["id"], choices[t["id"]]["route"]) for t in tasks]
    controls = [(t["id"], arm) for i,t in enumerate(tasks)
                for arm in ARMS[i%3:]+ARMS[:i%3] if arm != choices[t["id"]]["route"]]
    return selected + controls


async def run():
    spec = json.loads(FIXTURE.read_bytes())
    cfg = load_env()
    index = {}
    for rec in spec["records"]:
        index.setdefault(rec["topic"], set()).add(rec["packet"])
    tasks = {t["id"]: t for t in spec["tasks"]}
    choices = {k: predict(t["fields"].keys(), index) for k, t in tasks.items()}
    order = schedule(spec["tasks"], choices)
    packets = [{r["id"]:r["text"] for r in spec["records"] if r["packet"] == period} for period in ("apr", "may")]
    root = ROOT/"outputs/research"/("demo2-agenda-preflight-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True, exist_ok=False)
    freeze = dict(spec=spec, choices=choices, order=order, model=cfg["LLM_MODEL"], prompts=digest([FINAL, READ, CRITIQUE, REVISE]),
        sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (FIXTURE, PROTOCOL, Path(__file__), Path(__file__).with_name("demo2_equal_calls.py"))})
    write(root/"freeze.json", freeze)
    print(root, flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
            headers={"Authorization": "Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def call(msg):
            return await invoke(client, cfg["LLM_MODEL"], msg)
        for seq, (key, arm) in enumerate(order,1):
            t = tasks[key]
            out, receipts, nested = await run_arm(call, arm, dict(task=t["request"], fields=t["fields"]), *packets,
                                                    final_prompt=FINAL, reader_prompt=READ)
            for label, answer, calls in [(arm,out,receipts)]+([("direct",*nested)] if nested else []):
                write(root/f"{key}-{label}.json", dict(task=key, arm=label, seq=seq, answer=answer, calls=calls,
                                                       score=score(t, answer)))
            print(seq, key, arm, score(t, out)["passed"], flush=True)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    asyncio.run(run())
