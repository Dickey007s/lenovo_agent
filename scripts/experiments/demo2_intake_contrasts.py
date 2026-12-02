"""Current action-item extraction audit, same notes with and without a provider."""

import argparse
import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from services.api.app.application import minutes_splitter as ms
from .demo2_route_quality_pilot import load_env
from .replay_demo2_manifest_v2 import ROOT, digest

CASES = Path(__file__).with_name("demo2_intake_contrasts.json")


def score(case, todos):
    covered = set()
    for todo in todos:
        text = todo.title + todo.instruction
        matches = [k for k in case["active"] if k in text]
        if (
            len(matches) == 1
            and matches[0] not in covered
            and not any(k in text for k in case["inactive"])
            and matches[0] in todo.source_quote
            and todo.source_quote in case["minutes"]
        ):
            covered.add(matches[0])
    tp = len(covered)
    return dict(
        tp=tp,
        fp=len(todos) - tp,
        fn=len(case["active"]) - tp,
        clean=len(todos) == tp == len(case["active"]),
    )


async def run(stage):
    spec = json.loads(CASES.read_bytes())
    cfg = load_env()
    rows = []
    for c in spec["cases"]:
        for route in ("rules_only", "model_enabled"):
            enabled = route == "model_enabled"
            result = await ms.split_minutes(
                c["minutes"],
                base_url=cfg["LLM_BASE_URL"] if enabled else "",
                api_key=cfg["LLM_API_KEY"] if enabled else "",
                model=cfg["LLM_MODEL"],
            )
            row = dict(
                case=c["id"],
                route=route,
                method=result.method,
                n=len(result.todos),
                score=score(c, result.todos),
                todos=[x.model_dump() for x in result.todos],
            )
            rows.append(row)
            print(c["id"], route, result.method, len(result.todos), row["score"], flush=True)
    target = (
        ROOT
        / "outputs/research"
        / f"demo2-intake-{stage}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}.json"
    )
    with target.open("x", encoding="utf-8") as f:
        json.dump(
            dict(
                stage=stage,
                manifest=digest(spec),
                model=cfg["LLM_MODEL"],
                implementation=hashlib.sha256(Path(ms.__file__).read_bytes()).hexdigest(),
                rows=rows,
            ),
            f,
            ensure_ascii=False,
            indent=2,
        )
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["before", "after"])
    asyncio.run(run(parser.parse_args().stage))
