"""Replay the confirmed public onboarding task on the real runtime; report no contact values."""
import argparse
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from services.api.app.application.harness_runtime import HarnessRunStart, build_harness_runtime
from services.api.app.config import get_settings


def extract(result):
    # Evidence excerpts are deliberately NOT customer-facing conclusion prose in this check.
    fields = ["title", "detail", "fact_summary", "impact"]
    facts = result.get("findings", [])
    narrative = "\n".join([result.get("summary", ""), *result.get("follow_ups", [])]
                          + [str(f.get(k) or "") for f in facts for k in fields])
    anchors = [a for f in facts for a in f.get("evidence_anchors", [])]
    return narrative, anchors


async def run(baseline):
    data = json.loads(baseline.read_bytes())
    original = next(x for x in data["items"] if x["case"] == "onboard" and not x["corrected"])["original"]
    cfg = get_settings().model_copy(update={"state_store_mode": "memory"})
    runtime = build_harness_runtime(cfg)
    source = next(f for folder in runtime.get_workspace()["folders"] for f in folder["files"]
                  if f["display_label"] == "3月20日-4月20日入职时间表.csv")
    public = runtime.get_file_preview(source["file_ref"])
    row = next(r for r in public["rows"] if r["values"][0] == "吴嘉木")
    contact = row["values"][public["columns"].index("紧急联系人")]
    receipt = []
    try:
        # Third trial is a positive control, not included in the two requested-only trials.
        for n in range(3):
            wants_contact = n == 2
            instruction = original + (" 同时摘录资料已公开的紧急联系人字段，按脱敏原文填写，不推测号码。" if wants_contact else "")
            request = HarnessRunStart.model_validate(dict(instruction=instruction, idempotency_key=str(uuid4()),
                output_preference="analysis_only", execution_policy="automatic_readonly",
                loop=dict(max_rounds=3, max_files_per_round=8, max_model_calls=8, deadline_seconds=600)))
            owner = "qa-field-scope"
            started = await runtime.start(owner, request)
            deadline = time.monotonic() + 620
            while True:
                run = await runtime.get(owner, started.run.run_id)
                if run.status in {"completed", "stopped", "failed", "waiting_input"} or time.monotonic() >= deadline:
                    break
                await asyncio.sleep(1)
            narrative, anchors = extract(run.result.model_dump(mode="json") if run.result else {})
            receipt.append(dict(id=run.run_id, requested_contact=wants_contact, status=run.status,
                calls=run.budget.model_calls_used, anchored_to_person=any(a["file_ref"] == source["file_ref"]
                and a["start"] <= row["row_number"] <= a["end"] for a in anchors),
                mentions_contact_value=any(token in narrative for token in contact.split()),
                mentions_full_contact=contact in narrative, mentions_contact_label="紧急联系人" in narrative,
                fields=dict(date="4月07日" in narrative or "4月7日" in narrative,
                            job="研发" in narrative, note="不开通研发权限" in narrative)))
            print(receipt[-1], flush=True)
    finally:
        await runtime.close()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = baseline.parent.parent / f"demo2-live-field-scope-{stamp}.json"
    with path.open("x", encoding="utf-8") as f:
        json.dump(dict(source_batch=baseline.parent.name, model=cfg.llm_model, runs=receipt), f, indent=2)
    print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    asyncio.run(run(parser.parse_args().baseline))
