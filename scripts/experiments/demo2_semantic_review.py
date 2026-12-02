"""Paired review on contrastive, synthetic office notes; no tools or external actions."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

CASES = Path(__file__).with_name("demo2_semantic_review_cases.json")
SYSTEM = ('请作为只读办公助手整理待办。返回 JSON {"answer":"选项原文","refs":["S1"]}。'
          '选择当前有效的结论。引用足以支持完整结论的所有必要行，保留间接引用的前提。')
REVIEW = "逐条核对待办、适用对象、决定是否生效及必要来源。保留正确项，修正错误，输出相同 JSON。"
COUNTER_REVIEW = ("先从最后一行向前检查。找出会推翻初稿的有效例外、撤回或授权变化，再沿其引用回查前提。"
                  "若只是建议，保留已生效的规则。最后输出相同 JSON。")


def score(result, variant):
    obj = result if isinstance(result, dict) else {}
    refs = obj.get("refs")
    valid = isinstance(refs, list) and all(isinstance(r, str) for r in refs)
    return {"decision": obj.get("answer") == variant["answer"],
            "evidence": valid and len(set(refs)) == len(refs)
            and set(variant["required"]) <= set(refs) <= set(variant["allowed"])}


def projection(result, choices, sources):
    # Keep only catalog IDs to distinguish a wrong choice from an unreadable answer.
    obj = result if isinstance(result, dict) else {}
    refs = obj.get("refs")
    return {"option": choices.index(obj["answer"])+1 if obj.get("answer") in choices else None,
            "source_ids": [r for r in refs if isinstance(r, str) and r in sources] if isinstance(refs, list) else None}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crossed", action="store_true", help="Cross review prompt with draft message role.")
    parser.add_argument("--holdout", action="store_true", help="Run the locked prompts on the second scene set.")
    args = parser.parse_args()
    crossed = args.crossed
    cfg = load_env()
    spec = json.loads((CASES.with_name("demo2_semantic_holdout.json") if args.holdout else CASES).read_bytes())
    rows = []
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                                 headers={"Authorization": "Bearer "+cfg["LLM_API_KEY"]}) as client:
        for i, case in enumerate(spec["pairs"]):
            for j, v in enumerate(case["variants"]):
                problem = dict(task=case["task"], choices=case["choices"],
                               sources={**case["sources"], "S3": v["line"], **case.get("tail", {})})
                base = [{"role": "system", "content": SYSTEM},
                        {"role": "user", "content": json.dumps(problem, ensure_ascii=False)}]
                raw, out, receipt = await invoke(client, cfg["LLM_MODEL"], base)
                row = {"pair": i+1, "variant": j+1, "draft": score(out, v), "receipt": receipt, "reviews": {},
                       "draft_projection": projection(out, case["choices"], problem["sources"])}
                if isinstance(raw, str):
                    row["draft_digest"] = digest(raw)
                    order = ["self", "fresh"]
                    if crossed:
                        order += ["self_counter", "fresh_counter"]
                    offset = (2*i+j) % len(order) if crossed else (i+j) % 2
                    for arm in order[offset:] + order[:offset]:
                        messages = base + [{"role": "assistant" if arm.startswith("self") else "user", "content": raw},
                                           {"role": "user", "content": COUNTER_REVIEW if arm.endswith("_counter") else REVIEW}]
                        _, result, call = await invoke(client, cfg["LLM_MODEL"], messages)
                        row["reviews"][arm] = dict(score=score(result, v), receipt=call,
                                                   projection=projection(result, case["choices"], problem["sources"]))
                print(i+1, j+1, row["draft"], {k: a["score"] for k, a in row["reviews"].items()}, flush=True)
                rows.append(row)
    prefix = "demo2-counter-review-" if crossed else "demo2-semantic-"
    if args.holdout:
        prefix += "holdout-"
    path = ROOT/"outputs/research"/(prefix+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(dict(manifest_digest=digest(spec), manifest_id=spec["id"], model=cfg["LLM_MODEL"], crossed=crossed,
                       prompt_digest=digest([SYSTEM, REVIEW, COUNTER_REVIEW]), rows=rows), f, indent=2)
    print(path.name)


if __name__ == "__main__":
    asyncio.run(main())
