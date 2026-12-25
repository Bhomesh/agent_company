"""Tests for LLMClient — no NVIDIA_API_KEY required (offline / simulated).

The client is constructed without an API key and all chat() calls are driven
through httpx.MockTransport, so no real network is ever used.
"""

from __future__ import annotations

import httpx
import pytest

from core.llm_client import LLMClient, LLMError


# --------------------------------------------------------------------------- #
# Initialization without an API key
# --------------------------------------------------------------------------- #
def test_init_without_api_key(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    client = LLMClient()
    assert client.api_key == ""
    assert client.base_url == "https://integrate.api.nvidia.com/v1"
    assert client.model == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert client.temperature == 0.3
    client.close()


def test_init_with_explicit_key_and_overrides():
    client = LLMClient(
        api_key="test-key-123",
        base_url="http://localhost:8000/v1",
        model="custom-model",
        temperature=0.7,
        max_tokens=256,
        timeout_seconds=30,
        max_retries=1,
    )
    assert client.api_key == "test-key-123"
    assert client.base_url == "http://localhost:8000/v1"
    assert client.model == "custom-model"
    assert client.temperature == 0.7
    assert client.max_tokens == 256
    assert client.timeout == 30
    assert client.max_retries == 1
    client.close()


# --------------------------------------------------------------------------- #
# Usage tracking
# --------------------------------------------------------------------------- #
def test_usage_starts_at_zero():
    client = LLMClient()
    u = client.usage()
    assert u["calls"] == 0
    assert u["prompt_tokens"] == 0
    assert u["completion_tokens"] == 0
    assert u["total_tokens"] == 0
    assert u["latency_seconds"] == 0.0
    assert u["model"] is not None
    client.close()


# --------------------------------------------------------------------------- #
# close()
# --------------------------------------------------------------------------- #
def test_close_is_idempotent():
    client = LLMClient()
    client.close()
    client.close()  # must not raise


# --------------------------------------------------------------------------- #
# chat() driven by a mock transport (no network, no API key)
# --------------------------------------------------------------------------- #
def _success_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "model": "test-model",
            "choices": [
                {"message": {"role": "assistant", "content": "  simulated answer  "}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 7, "completion_tokens": 4, "total_tokens": 11},
        },
    )


def test_chat_returns_content_and_tracks_usage():
    client = LLMClient(api_key="dummy")
    client._client = httpx.Client(
        base_url=client.base_url, transport=httpx.MockTransport(lambda req: _success_response())
    )

    text = client.chat(system_prompt="sys", user_prompt="user", role_label="tester")
    assert text == "simulated answer"

    u = client.usage()
    assert u["calls"] == 1
    assert u["prompt_tokens"] == 7
    assert u["completion_tokens"] == 4
    assert u["total_tokens"] == 11
    assert u["latency_seconds"] >= 0.0
    client.close()


def test_chat_falls_back_to_reasoning_content():
    client = LLMClient(api_key="dummy")

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "model": "test-model",
                "choices": [{"message": {"role": "assistant", "reasoning_content": "  reasoned  "}}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 2},
            },
        )

    client._client = httpx.Client(
        base_url=client.base_url, transport=httpx.MockTransport(handler)
    )
    text = client.chat(system_prompt="sys", user_prompt="user")
    assert text == "reasoned"
    assert client.usage()["calls"] == 1
    client.close()


def test_chat_non_200_raises_llm_error():
    client = LLMClient(api_key="dummy")

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": "boom"}})

    client._client = httpx.Client(
        base_url=client.base_url, transport=httpx.MockTransport(handler)
    )
    with pytest.raises(LLMError) as exc:
        client.chat(system_prompt="sys", user_prompt="user")
    assert "HTTP 500" in str(exc.value)
    client.close()
