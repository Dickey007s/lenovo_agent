from types import SimpleNamespace

import httpx
import pytest

from services.api.app.application import harness_runtime as harness
from services.api.app.application import minutes_splitter
from services.api.app.config import Settings


@pytest.mark.parametrize("setting", [True, False])
def test_config_reaches_both_harness_adapters(setting):
    config = Settings(_env_file=None, llm_trust_env=setting, state_store_mode="memory")
    runtime = harness.build_harness_runtime(config)
    assert runtime.planner.trust_env is setting
    assert runtime.analyst.trust_env is setting


@pytest.mark.asyncio
async def test_planner_and_analyst_disclose_connection_failure_without_raw_detail(monkeypatch):
    async def disconnected(*args, **kwargs):
        raise httpx.RemoteProtocolError("private proxy detail")

    monkeypatch.setattr(httpx.AsyncClient, "post", disconnected)
    kwargs = {"base_url": "https://example.invalid", "api_key": "test-only", "trust_env": False}
    planner = harness.OpenAICompatibleHarnessPlanner(**kwargs)
    analyst = harness.OpenAICompatibleHarnessAnalyst(**kwargs)
    plan = SimpleNamespace(units=[], skill_ids=[], model_dump=lambda **_: {})
    for attempt in (
        planner.plan(scenario={}, files=[]),
        analyst.analyze(instruction="read only", plan=plan, files=[]),
    ):
        with pytest.raises(harness.HarnessModelError) as error:
            await attempt
        assert error.value.called and error.value.failure_kind == "provider_transport"
        assert "private proxy detail" not in str(error.value)


@pytest.mark.asyncio
async def test_minutes_honors_opt_in_but_retains_fallback(monkeypatch):
    options = []
    original = httpx.AsyncClient

    def disconnected(request):
        raise httpx.ConnectError("unavailable", request=request)

    def configure(**kwargs):
        options.append(kwargs["trust_env"])
        return original(transport=httpx.MockTransport(disconnected), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", configure)
    result = await minutes_splitter.split_minutes(
        "Review the proposal and prepare a summary before next week.",
        base_url="https://example.invalid", api_key="test-only", model="deepseek-v4-pro",
        trust_env=False,
    )
    assert options == [False]
    assert result.method == "rules"
