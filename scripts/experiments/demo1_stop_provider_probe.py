"""Classify provider refusal on the frozen Demo 1 plan without retaining private payloads."""

import argparse
import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import httpx

from services.api.app.application.benchmark_workspace_catalog import BenchmarkWorkspaceCatalog
from services.api.app.application.harness_runtime import (
    HarnessModelError,
    HarnessPlan,
    OpenAICompatibleHarnessAnalyst,
)
from services.api.app.config import get_settings


def reason_tag(message):
    normalized = message.casefold()
    for term, tag in (
        ("max_tokens", "output_token_parameter"),
        ("context length", "context_length"),
        ("quota", "quota"),
        ("rate limit", "rate_limit"),
        ("response_format", "response_format"),
        ("sensitive", "content_rejected"),
    ):
        if term in normalized:
            return tag
    return "unclassified"


async def probe(snapshot, cap):
    settings = get_settings()
    runtime = OpenAICompatibleHarnessAnalyst(
        base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=60,
    )
    files = BenchmarkWorkspaceCatalog().agent_file_inputs(snapshot["rounds"][0]["input_file_refs"])
    events = []
    original = httpx.AsyncClient.post

    async def record(client, url, **kwargs):
        # Only the alternative cap changes. Do not persist messages, bodies, or headers.
        if cap is not None:
            kwargs["json"]["max_tokens"] = cap
        row = {"max_tokens": kwargs["json"]["max_tokens"]}
        events.append(row)
        response = await original(client, url, **kwargs)
        row["http"] = response.status_code
        try:
            payload = response.json()
            if not response.is_success:
                error = payload.get("error")
                message = error.get("message", "") if isinstance(error, dict) else ""
                row["reason_tag"] = reason_tag(message) if isinstance(message, str) else "unclassified"
            else:
                row["finish_reason"] = payload["choices"][0].get("finish_reason")
        except (ValueError, TypeError, KeyError, IndexError):
            row["envelope_complete"] = False
        return response

    with patch.object(httpx.AsyncClient, "post", record):
        try:
            result = await runtime.analyze(
                instruction=snapshot["rounds"][0]["question"],
                plan=HarnessPlan.model_validate(snapshot["rounds"][0]["plan"]),
                files=files,
            )
            outcome = {"parsed": True, "findings": len(result.findings)}
        except HarnessModelError as exc:
            outcome = {"parsed": False, "failure_kind": exc.failure_kind}
    return {"responses": events, **outcome}


async def run(source, out):
    frozen = json.loads(source.read_bytes())
    readout = {"current": await probe(frozen, None), "reduced_cap": await probe(frozen, 4000)}
    with out.open("x", encoding="utf-8") as stream:
        json.dump(readout, stream, indent=2)
    print(json.dumps(readout))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    asyncio.run(run(args.source, args.out))
