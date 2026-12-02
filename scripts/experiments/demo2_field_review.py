"""Matched field-scope and factuality review on four de-identified, real Demo2 outputs."""
import argparse
import asyncio
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest
from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog

SPEC = Path(__file__).with_name("demo2_field_review_cases.json")
SOURCE = ROOT / "outputs/research/demo2-live-minutes-2026-11-21T134015955Z"
DIM = ("outside", "missing", "wrong")
ARMS = ("direct", "serial", "isolated")
SCHEMA = {
    "onboard": ("3月20日-4月20日入职时间表.csv", 14,
                ["姓名", "入职日期", "岗位系列", "紧急联系人", "特殊备注"],
                ["入职日期", "岗位系列", "特殊备注"], ["姓名"], ["紧急联系人"]),
    "ledger": ("2026往来明细.xlsx", 3,
               ["科目名称", "客商名称", "期初方向", "期初余额", "本期借方", "本期贷方", "借方累计", "贷方累计", "期末方向", "期末余额"],
               ["期初方向", "期初余额", "本期借方", "本期贷方", "期末方向", "期末余额"], ["科目名称", "客商名称"], ["借方累计", "贷方累计"]),
}


def freeze():
    catalog = BenchmarkWorkspaceCatalog()
    files = [f for folder in catalog.public_workspace()["folders"] for f in folder["files"]]
    tables, drafts = {}, {}
    for name, (file, rownum, ids, required, keys, extra) in SCHEMA.items():
        source = next(f for f in files if f["display_label"] == file)
        preview = catalog.public_file(source["file_ref"])
        row = next(r for r in preview["rows"] if r["row_number"] == rownum)
        expected = ["方向" if x in {"期初方向", "期末方向"} else x for x in ids]
        if preview["columns"] != expected or len(row["values"]) != len(ids):
            raise ValueError("Source headings no longer match the declared contract")
        vals = dict(zip(ids, row["values"], strict=True))
        if (name == "onboard" and vals["姓名"] != "吴嘉木") or (name == "ledger" and
                ("绵阳长城" not in vals["客商名称"] or "其他应收往来" not in vals["科目名称"])):
            raise ValueError("Source row identity changed")
        private_contact = vals.get("紧急联系人")
        if private_contact:
            vals["紧急联系人"] = "样例联系人甲（脱敏）"
        tables[name] = dict(source=source["file_ref"], row=rownum, values=vals, required=required, keys=keys, extra=extra)
        for n in (1, 2):
            snapshot = json.loads((SOURCE/f"batch-{n}.json").read_bytes())
            run = next(r for r in snapshot["runs"] if r["case"] == name)
            finding, = run["publicFindings"]
            text = "\n".join(finding[k] for k in ("title", "fact", "detail"))
            drafts[f"{name}-{n}"] = dict(text=text.replace(private_contact, vals["紧急联系人"]) if private_contact else text,
                                         original_digest=digest(text), run=run["id"])
    with SPEC.open("x", encoding="utf-8") as f:
        json.dump(dict(tables=tables, drafts=drafts), f, ensure_ascii=False, indent=2)


def cases(spec):
    for name, table in spec["tables"].items():
        for n in (1, 2):
            for expanded in (False, True):
                required = table["required"] + (table["extra"] if expanded else [])
                problem = dict(required=required, identifiers=table["keys"], row=table["values"],
                               draft=spec["drafts"][f"{name}-{n}"]["text"])
                gold = {"outside": table["extra"] if n == 1 and not expanded else [],
                        "missing": table["extra"] if n == 2 and expanded else [],
                        "wrong": ["借方累计"] if name == "ledger" and n == 1 else []}
                yield f"{name}-{n}-{'wide' if expanded else 'narrow'}", problem, gold


COMMON = ("你检查一份只读交付的正文。row是唯一适用的原始行，空字符串是空白，不能当零。"
          "required是必须交付的字段；identifiers用于说明是哪一行，可以写也可以不写。"
          "原始行中存在某列不代表可以写入正文。只判断draft，不审计证据附件。"
          "仅输出所要求的JSON键，每个值是去重的字段名数组，字段名必须与row一致，没有问题填空数组。")
RULES = {"outside": "outside：正文陈述了超出required及identifiers的字段值，包括说该字段为空。",
         "missing": "missing：required里哪些字段在正文中没有给出值，明确写了空白也算给出。",
         "wrong": "wrong：正文中哪些字段的陈述与row冲突。即使该字段本不该出现也要核对。"}


def parse(obj, dims, columns):
    if not isinstance(obj, dict) or set(obj) != set(dims):
        return None
    for k in dims:
        a = obj[k]
        if not isinstance(a, list) or any(not isinstance(x, str) or x not in columns for x in a) or len(set(a)) != len(a):
            return None
    return {k: sorted(obj[k]) for k in dims}


async def review(call, problem, arm):
    async def step(dims, prior=None):
        payload = dict(problem)
        if prior is not None:
            payload["前序核对结果"] = prior
        prompt = COMMON + "".join(RULES[k] for k in dims)
        _, obj, receipt = await call([{"role": "system", "content": prompt},
                                      {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}])
        return parse(obj, dims, problem["row"]), receipt

    if arm == "direct":
        out, r = await step(DIM)
        return out, [r]
    if arm == "serial":
        left = await step(DIM[:2])
        right = await step(DIM[2:], left[0])
    else:
        left, right = await asyncio.gather(step(DIM[:2]), step(DIM[2:]))
    return (None if left[0] is None or right[0] is None else {**left[0], **right[0]}), [left[1], right[1]]


def classify(out, gold):
    if out is None:
        return "invalid", False
    bad, flagged = any(gold.values()), any(out.values())
    return ("intercepted" if flagged else "escaped") if bad else ("false_alarm" if flagged else "retained"), all(
        sorted(out[k]) == sorted(gold[k]) for k in DIM)


def summary(rows):
    report = {}
    for arm in ARMS:
        group = [r for r in rows if r["arm"] == arm]
        decisions = Counter(r["decision"] for r in group)
        receipts = [x for r in group for x in r["receipts"]]
        report[arm] = dict(decisions=dict(decisions), exact=sum(r["exact"] for r in group), n=len(group),
                           calls=len(receipts), tokens=sum(r.get("tokens") or 0 for r in receipts),
                           missing_usage=sum(r.get("tokens") is None for r in receipts))
    return report


async def run():
    spec = json.loads(SPEC.read_bytes())
    cfg = load_env()
    rows = []
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}, trust_env=False) as client:
        async def call(msg):
            return await invoke(client, cfg["LLM_MODEL"], msg)
        for i, (key, problem, gold) in enumerate(cases(spec)):
            for arm in ARMS[i%3:] + ARMS[:i%3]:
                out, receipts = await review(call, problem, arm)
                decision, exact = classify(out, gold)
                rows.append(dict(case=key, arm=arm, gold=gold, output=out, decision=decision, exact=exact, receipts=receipts))
                print(key, arm, decision, exact, flush=True)
    dest = ROOT/"outputs/research"/("demo2-field-review-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json")
    with dest.open("x", encoding="utf-8") as f:
        json.dump(dict(spec_digest=digest(spec), prompt_digest=digest([COMMON,RULES]), model=cfg["LLM_MODEL"],
                       rows=rows, summary=summary(rows)), f, ensure_ascii=False, indent=2)
    print(dest, summary(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--freeze", action="store_true")
    args = p.parse_args()
    if args.freeze:
        freeze()
    else:
        asyncio.run(run())
