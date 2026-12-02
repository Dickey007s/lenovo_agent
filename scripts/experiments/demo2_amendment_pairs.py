"""Frozen, local research replay. No product routing or external action."""
import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import httpx

from .demo2_review_quality import invoke
from .demo2_route_quality_pilot import load_env
from .demo2_split_exception import messages


SPEC = Path(__file__).with_suffix(".json")
VERSIONS = ("before", "after", "reworded")
REVIEWS = ("self", "serial", "blind")
ENTRY = ("adoption documented", "adoption not established by supplied record")
BASE = ('Use only the supplied record up to its cutoff. Return a JSON object keyed by the requested '
        'fields, each {"value":"exact option","refs":["record ID"]}. Use the smallest sufficient '
        'set: identify the specific proposal, and cite its disposition if established. A vote on '
        'another change is not a vote on this one. No outside knowledge, explanations or actions.')
FULL = BASE + " Check both fields of your draft. Return the entire revised record."
FIELD = BASE + " Your remit is only the entry field. Return only that field."


def packet(m, version):
    sources = dict(m["common"])
    if version != "before":
        sources["V"] = m[version]
    return dict(task=m["task"], records=sources,
                fields={"content": m["choices"], "entry": list(ENTRY)})


def valid_row(cell, choices, refs):
    if not isinstance(cell, dict) or set(cell) != {"value", "refs"}:
        return False
    cited = cell["refs"]
    return (cell["value"] in choices and isinstance(cited, list)
            and all(type(v) is str and v in refs for v in cited)
            and len(cited) == len(set(cited)) and bool(cited))


def score(m, version, out):
    p = packet(m, version)
    cells = out if isinstance(out, dict) else {}
    status = ENTRY[version == "before"]
    exact = set(cells) == set(p["fields"])
    results = {}
    for field, truth, refs in [("content", m["correct_content"], {"M"}),
                               ("entry", status, {"M"} if version == "before" else {"M", "V"})]:
        c = cells.get(field)
        valid = valid_row(c, p["fields"][field], p["records"])
        value_ok = isinstance(c, dict) and c.get("value") == truth
        results[field] = dict(value=value_ok, evidence=valid and set(c["refs"]) == refs)
    return dict(passed=exact and all(all(r.values()) for r in results.values()), fields=results,
                false_approval=version == "before" and isinstance(cells.get("entry"), dict)
                and cells["entry"].get("value") == ENTRY[0])


def merge(draft, patch):
    if not isinstance(draft, dict) or set(draft) != {"content", "entry"}:
        return None
    if not isinstance(patch, dict) or set(patch) != {"entry"}:
        return None
    return dict(content=draft["content"], entry=patch["entry"])


def review_messages(p, draft, arm):
    base = messages(BASE, p)
    if arm == "self":
        return base + [dict(role="assistant", content=json.dumps(draft)),
                       dict(role="user", content=FULL)]
    info = dict(task=p["task"], records=p["records"], fields={"entry": p["fields"]["entry"]})
    if arm == "serial":
        info["prior_draft"] = draft
    return messages(FIELD, info)


def write(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


async def run(folder):
    cfg = load_env()
    spec = json.loads(SPEC.read_bytes())
    folder.mkdir(exist_ok=False, parents=True)
    plan = [(m, v) for i, v in enumerate(VERSIONS)
            for m in (spec["meetings"] if i % 2 == 0 else reversed(spec["meetings"]))]
    write(folder / "freeze.json", dict(spec=spec, frozen_at=datetime.now(timezone.utc).isoformat(),
          model=cfg["LLM_MODEL"], prompts=[BASE, FULL, FIELD],
          modules_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                          [Path(__file__), Path(__file__).with_name("demo2_review_quality.py"), SPEC]},
          order=[[m["meeting"], v] for m, v in plan], chosen_arm="draft"))
    async with httpx.AsyncClient(base_url=cfg["LLM_BASE_URL"].rstrip("/")+"/", timeout=45,
                                 trust_env=False, headers={"Authorization": "Bearer "+cfg["LLM_API_KEY"]}) as client:
        async def trial(i, m, v):
            p = packet(m, v)
            _, draft, receipt = await invoke(client, cfg["LLM_MODEL"], messages(BASE, p))
            arms = dict(draft=dict(out=draft, call=receipt, score=score(m, v, draft)))
            for arm in REVIEWS[i % 3:] + REVIEWS[:i % 3]:
                _, patch, rc = await invoke(client, cfg["LLM_MODEL"], review_messages(p, draft, arm))
                out = patch if arm == "self" else merge(draft, patch)
                arms[arm] = dict(out=out, patch=patch, call=rc, score=score(m, v, out))
            write(folder / f"{m['meeting']}-{v}.json", dict(meeting=m["meeting"], version=v, arms=arms))
        # Two meeting requests at a time. No feedback from one comparison into another.
        for i in range(0, len(plan), 2):
            await asyncio.gather(*(trial(j, *plan[j]) for j in range(i, min(i+2, len(plan)))))
    print(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_folder", type=Path)
    asyncio.run(run(parser.parse_args().new_folder))
