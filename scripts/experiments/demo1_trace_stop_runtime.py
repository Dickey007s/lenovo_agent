"""Run the existing two Demo 1 POSTs in a fresh in-memory API and retain safe receipts."""

import argparse
import asyncio
import json
from hashlib import sha256
from pathlib import Path
from time import monotonic
from unittest.mock import patch
from uuid import uuid4

import httpx

from services.api.app.config import get_settings
from .demo1_stop_provider_probe import reason_tag
from .demo2_long_document import save


async def run(source: Path, out: Path, *, ignore_system_proxy: bool = False):
    frozen = {
        key: json.loads((source / f"{key}-start.json").read_bytes())["payload"]
        for key in ("normal", "request")
    }
    for payload in frozen.values():
        if (payload["output_preference"] != "analysis_only" or payload.get("action")
                or payload.get("simulated") or payload["loop"]["max_model_calls"] > 6):
            raise ValueError("not a bounded real readonly case")
    out.mkdir(parents=True, exist_ok=False)
    settings = get_settings()
    save(out / "freeze.json", {
        "cases": list(frozen),
        "old_requests_sha256": {
            key: sha256((source / f"{key}-start.json").read_bytes()).hexdigest() for key in frozen
        },
        "runtime": "production FastAPI app, fresh in-memory stores, live configured model",
        "configured_llm_trust_env": settings.llm_trust_env,
        "provider_trust_env_override": False if ignore_system_proxy else None,
    })
    settings.state_store_mode = "memory"
    settings.database_dsn = ""
    settings.langgraph_checkpoint_dsn = ""
    from services.api.app.main import create_app

    app = create_app()
    rows = []
    original = httpx.AsyncClient.post

    async def trace(client, url, **kwargs):
        if not str(url).endswith("/chat/completions"):
            return await original(client, url, **kwargs)
        payload = kwargs["json"]
        system, user = payload["messages"][:2]
        family = "analyst" if "办公数据分析 Agent" in system["content"] else "other_model"
        matching = [key for key, value in frozen.items() if value["instruction"] in user["content"]]
        # JSON may escape a newline in the original instruction.
        if not matching:
            matching = [key for key, value in frozen.items()
                        if value["instruction"].split("。", 1)[0] in user["content"]]
        row = {"role": family, "case": matching[0] if len(matching) == 1 else "unbound",
               "max_tokens": payload.get("max_tokens"),
               "request_chars": sum(len(item["content"]) for item in (system, user))}
        rows.append(row)
        try:
            if ignore_system_proxy:
                async with httpx.AsyncClient(timeout=client.timeout, trust_env=False) as direct:
                    response = await original(direct, url, **kwargs)
            else:
                response = await original(client, url, **kwargs)
        except httpx.HTTPError as exc:
            row["transport_error"] = type(exc).__name__
            raise
        row["http"] = response.status_code
        try:
            body = response.json()
            if response.is_success:
                choice = body["choices"][0]
                finish = choice.get("finish_reason")
                row["finish"] = finish if finish in {"stop", "length", "content_filter"} else "other"
                content = choice["message"].get("content")
                row["text_chars"] = len(content) if isinstance(content, str) else None
            else:
                error = body.get("error")
                message = error.get("message") if isinstance(error, dict) else ""
                row["error_type"] = reason_tag(message) if isinstance(message, str) else "unclassified"
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            row["response_shape"] = "incomplete"
        return response

    with patch.object(httpx.AsyncClient, "post", trace):
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://isolated",
        ) as api:
            async def one(key, payload):
                suffix = uuid4().hex
                headers = {"x-user-id": f"qa-demo1-trace-{key}-{suffix}"}
                proposed = {**payload, "idempotency_key": f"trace-{suffix}"}
                response = await api.post("/v1/harness/runs", json=proposed, headers=headers)
                response.raise_for_status()
                run_id = response.json()["run"]["run_id"]
                deadline = monotonic() + 270
                while True:
                    current = await api.get("/v1/harness/runs/" + run_id, headers=headers)
                    current.raise_for_status()
                    snapshot = current.json()
                    if snapshot["status"] in {"completed", "failed", "stopped", "paused", "waiting_input"}:
                        break
                    if monotonic() >= deadline:
                        raise TimeoutError("production runtime did not settle")
                    await asyncio.sleep(1)
                save(out / f"{key}-snapshot.json", snapshot)
                print(json.dumps({"case": key, "status": snapshot["status"],
                                  "calls": snapshot["budget"]["model_calls_used"]}), flush=True)

            try:
                await asyncio.gather(*(one(key, payload) for key, payload in frozen.items()))
            finally:
                save(out / "transport.json", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--ignore-system-proxy", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.source, args.out, ignore_system_proxy=args.ignore_system_proxy))
