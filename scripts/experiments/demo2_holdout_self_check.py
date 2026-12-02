"""Complete the missing holdout self-check arm from each frozen direct draft."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .demo2_equal_calls import CRITIQUE, REVISE
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .demo2_split_exception import FINAL, READ, messages, score
from .replay_demo2_manifest_v2 import ROOT, digest


def pair_inputs(archive, spec):
    if archive["manifest_digest"] != digest(spec) or archive["prompt_digest"] != digest([READ, FINAL]):
        raise ValueError("Holdout manifest or initial prompt changed")
    direct = [r for r in archive["rows"] if r["arm"] == "direct"]
    by_id = {(r["case"], r["variant"]): r for r in direct}
    expected = {(c["id"], v) for c in spec["pairs"] for v in range(1, len(c["variants"]) + 1)}
    if set(by_id) != expected or len(by_id) != len(direct):
        raise ValueError("Incomplete or duplicate original draft")
    for c in spec["pairs"]:
        for v, gold in enumerate(c["variants"], 1):
            row = by_id[c["id"], v]
            task = dict(task=c["task"], fields=c["fields"], sources={**c["body"], **c["annex"], "S4": gold["line"]})
            base = messages(FINAL, task)
            old = row["calls"]
            if len(old) != 1 or old[0]["input_digest"] != digest(base) or row["review_items"] is None:
                raise ValueError("Original call or structured draft unavailable")
            draft = dict(items=row["review_items"])
            if score(draft, c["fields"], gold) != row["score"]:
                raise ValueError("Retained draft no longer reproduces its score")
            yield c, v, gold, row, base + [
                dict(role="assistant", content=json.dumps(draft, ensure_ascii=False)),
                dict(role="user", content=CRITIQUE)]


async def run(path):
    archive = json.loads(path.read_bytes())
    spec = json.loads(Path(__file__).with_name("demo2_rework_holdout.json").read_bytes())
    pairs = list(pair_inputs(archive, spec))
    cfg = load_env()
    if cfg["LLM_MODEL"] != archive["model"]:
        raise ValueError("Configured model differs from frozen baseline")
    root = ROOT/"outputs/research"/("demo2-holdout-self-check-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    root.mkdir(parents=True, exist_ok=False)
    def write(name, value):
        with (root/name).open("x", encoding="utf8") as f:
            json.dump(value, f, indent=2, ensure_ascii=False)
    write("freeze.json", dict(model=archive["model"], archive_digest=digest(archive), prompts=digest([CRITIQUE, REVISE]),
        scope="all six canonical direct drafts; no gold or route scores sent; two new calls per draft, no retry",
        ordered_pairs=[(c["id"], v) for c, v, *_ in pairs]))
    print(root, flush=True)
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
            headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        for c, v, gold, old, history in pairs:
            _, critique, audit = await invoke(client, archive["model"], history)
            calls, out = [*old["calls"], audit], None
            if isinstance(critique, dict):
                _, out, rev = await invoke(client, archive["model"], history+[
                    dict(role="assistant", content=json.dumps(critique, ensure_ascii=False)), dict(role="user", content=REVISE)])
                calls.append(rev)
            verdict = score(out, c["fields"], gold)
            write(f"{c['id']}-{v}.json", dict(case=c["id"], variant=v, arm="full_history", calls=calls,
                answer=out, score=verdict))
            print(c["id"], v, verdict["deliverable"], len(calls)-1, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("original_archive", type=Path)
    asyncio.run(run(p.parse_args().original_archive))
