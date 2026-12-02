"""OpenAI-compatible multimodal LLM client with usage tracking and vision fallback."""

from __future__ import annotations

import time
from urllib.parse import urlparse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


@dataclass
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    trust_env: bool = True
    thinking_mode: str = "disabled"
    timeout_seconds: float = 240.0


def load_llm_config(
    repo_root: Path,
    *,
    model_override: str | None = None,
    thinking_override: str | None = None,
) -> LLMConfig:
    env_path = repo_root / ".env"
    raw: dict[str, str] = {}
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                raw[k.strip()] = v.strip().strip("\"'")
    base_url = raw.get("LLM_BASE_URL", "").rstrip("/")
    api_key = raw.get("LLM_API_KEY", "")
    model = model_override or raw.get("LLM_MODEL", "deepseek-v4.1-flash")
    trust_env = raw.get("LLM_TRUST_ENV", "true").strip().lower() not in {"0", "false", "no"}
    thinking_mode = (
        thinking_override.strip()
        if thinking_override is not None and thinking_override.strip()
        else (raw.get("LLM_THINKING_MODE", "disabled").strip() or "disabled")
    )
    if not base_url or not api_key:
        raise ValueError("LLM_BASE_URL and LLM_API_KEY must be configured in .env")
    return LLMConfig(
        base_url=base_url,
        api_key=api_key,
        model=model,
        trust_env=trust_env,
        thinking_mode=thinking_mode,
    )


@dataclass
class LLMCallReceipt:
    role: str
    model: str
    elapsed_ms: int
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    reasoning_chars: int = 0
    vision_attached: int = 0
    vision_fallback: bool = False
    error: str | None = None


def _strip_images(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict) and part.get("type") == "text":
                    parts.append(part.get("text", ""))
                elif isinstance(part, dict) and part.get("type") == "image_url":
                    parts.append("[image omitted: endpoint rejected multimodal payload]")
            cleaned.append({**msg, "content": "\n".join(parts)})
        else:
            cleaned.append(msg)
    return cleaned


def _count_images(messages: list[dict[str, Any]]) -> int:
    total = 0
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "image_url":
                    total += 1
    return total


class MultimodalLLMClient:
    """Thin, auditable OpenAI-compatible client supporting tool calls & vision fallback."""

    def __init__(self, cfg: LLMConfig) -> None:
        self.cfg = cfg
        self.receipts: list[LLMCallReceipt] = []
        self._vision_disabled = False

    def _build_client(self) -> httpx.Client:
        # Honor explicit trust_env and Windows ProxyOverride bypass rules.
        proxy: str | None = None
        if self.cfg.trust_env:
            host = urlparse(self.cfg.base_url).hostname or ""
            if not (host and urllib.request.proxy_bypass(host)):
                proxies = urllib.request.getproxies()
                proxy = proxies.get("https") or proxies.get("http")
        return httpx.Client(
            timeout=self.cfg.timeout_seconds,
            trust_env=self.cfg.trust_env,
            proxy=proxy,
        )

    def chat(
        self,
        *,
        role: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
        max_tokens: int | None = None,
        temperature: float = 0.0,
    ) -> tuple[dict[str, Any] | None, LLMCallReceipt]:
        t0 = time.perf_counter()
        use_messages = _strip_images(messages) if self._vision_disabled else messages
        img_count = _count_images(use_messages)
        vision_fallback = False
        effective_max_tokens = (
            max_tokens
            if max_tokens is not None
            else (16384 if self.cfg.thinking_mode == "enabled" else 8192)
        )

        for attempt in range(3):
            payload: dict[str, Any] = {
                "model": self.cfg.model,
                "messages": use_messages,
                "stream": False,
                "max_tokens": effective_max_tokens,
                "temperature": temperature,
            }
            if self.cfg.thinking_mode:
                payload["thinking"] = {"type": self.cfg.thinking_mode}
            if tools:
                payload["tools"] = tools
            if tool_choice is not None:
                payload["tool_choice"] = tool_choice

            try:
                with self._build_client() as client:
                    resp = client.post(
                        self.cfg.base_url + "/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.cfg.api_key}",
                            "Content-Type": "application/json",
                        },
                        json=payload,
                    )
                if resp.status_code == 400 and img_count > 0 and not self._vision_disabled:
                    # Endpoint or model does not accept image_url; fall back cleanly once.
                    self._vision_disabled = True
                    vision_fallback = True
                    use_messages = _strip_images(messages)
                    img_count = 0
                    continue
                if resp.status_code in {408, 429, 500, 502, 503, 504} and attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                resp.raise_for_status()
                body = resp.json()
                usage = body.get("usage") or {}
                choice_msg = body["choices"][0]["message"]
                reasoning_chars = len(choice_msg.get("reasoning_content") or "")
                receipt = LLMCallReceipt(
                    role=role,
                    model=self.cfg.model,
                    elapsed_ms=int((time.perf_counter() - t0) * 1000),
                    prompt_tokens=int(usage.get("prompt_tokens") or 0),
                    completion_tokens=int(usage.get("completion_tokens") or 0),
                    total_tokens=int(usage.get("total_tokens") or 0),
                    reasoning_chars=reasoning_chars,
                    vision_attached=img_count,
                    vision_fallback=vision_fallback,
                )
                self.receipts.append(receipt)
                return choice_msg, receipt
            except Exception as exc:
                if attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                receipt = LLMCallReceipt(
                    role=role,
                    model=self.cfg.model,
                    elapsed_ms=int((time.perf_counter() - t0) * 1000),
                    vision_attached=img_count,
                    vision_fallback=vision_fallback,
                    error=f"{type(exc).__name__}: {exc}"[:300],
                )
                self.receipts.append(receipt)
                return None, receipt

        raise AssertionError("unreachable")
