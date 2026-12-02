"""Second, predeclared transfer: own the cross-field citation before buying a review."""
import argparse
import asyncio
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

import httpx

from .demo2_amendment_pairs import BASE, ENTRY, REVIEWS, VERSIONS, packet, review_messages, score, valid_row, write
from .demo2_amendment_readout import bounded_entry
from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .demo2_split_exception import messages


SPEC = Path(__file__).with_suffix(".json")


def dispatch(p, draft):
    if not isinstance(draft, dict) or set(draft) != set(p["fields"]) or not all(
            valid_row(draft[k], opts, p["records"]) for k, opts in p["fields"].items()):
        return "blind", "invalid_draft"
    e, c = draft["entry"], draft["content"]
    if e["value"] == ENTRY[1] and not set(e["refs"]) <= set(c["refs"]):
        return "blind", "pending_with_additional_sources"
    return "local", "no_trigger"


def stand_alone(p, draft):
    if dispatch(p, draft)[1] == "invalid_draft":
        return draft
    e, c = draft["entry"], draft["content"]
    return dict(content=c, entry=dict(value=e["value"], refs=list(dict.fromkeys(e["refs"] + c["refs"]))))


async def run(folder):
    spec = json.loads(SPEC.read_bytes())
    cfg = load_env()
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "freeze.json", dict(spec=spec, model=cfg["LLM_MODEL"], at=datetime.now(timezone.utc).isoformat(),
          metric="same strict per-field contract, J_change and J_word; compare same adoption and citation rules",
          sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in
                  (Path(__file__), SPEC, *(SPEC.with_name(n) for n in
                  ("demo2_amendment_pairs.py", "demo2_amendment_readout.py", "demo2_review_quality.py")))}))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45, trust_env=False,
                                 headers={"Authorization":"Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def trial(m, v, i):
            p = packet(m, v)
            _, draft, first = await invoke(client, cfg["LLM_MODEL"], messages(BASE, p))
            route, reason = dispatch(p, draft)
            prefix = m["meeting"]+"-"+v
            write(folder / (prefix+"-choice.json"), dict(route=route, reason=reason, draft=draft, call=first,
                                                         at=datetime.now(timezone.utc).isoformat()))
            local = stand_alone(p, draft)
            out = dict(draft=draft, local=local)
            shadows = {}
            for a in REVIEWS[i % 3:]+REVIEWS[:i % 3]:
                _, patch, rc = await invoke(client, cfg["LLM_MODEL"], review_messages(p, draft, a))
                kept, why = bounded_entry(p, draft, patch)
                out[a] = stand_alone(p, kept)
                shadows[a] = dict(patch=patch, call=rc, disposition=why)
            out["policy"] = out[route]
            write(folder / (prefix+".json"), dict(out=out, shadows=shadows,
                  scores={a:score(m, v, x) for a, x in out.items()}))
        for i, v in enumerate(VERSIONS):
            await asyncio.gather(*(trial(m, v, i+j) for j, m in enumerate(spec["meetings"])))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("new_folder", type=Path)
    asyncio.run(run(p.parse_args().new_folder))
