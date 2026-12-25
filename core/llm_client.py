"""LLM Client — NVIDIA NIM (OpenAI-compatible) backend.

Wraps the NVIDIA integrate API so every agent can call an LLM for its role.
Handles reasoning-style models (content may arrive in `reasoning_content`),
retry with exponential backoff, and token/cost tracking.
"""

from __future__ import annotations

import asyncio
import os
import time
import json
import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("agent_company.llm")

DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"


class LLMClient:
    """Thin client over NVIDIA NIM chat/completions (OpenAI-compatible)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 1500,
        timeout_seconds: int = 90,
        max_retries: int = 3,
    ):
        self.api_key = api_key or os.environ.get("NVIDIA_API_KEY", "")
        self.base_url = (base_url or os.environ.get("NVIDIA_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.model = model or os.environ.get("NVIDIA_MODEL", DEFAULT_MODEL)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout_seconds
        self.max_retries = max_retries

        # Usage tracking (shared across the company)
        self.total_calls = 0
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_latency_seconds = 0.0

        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds, connect=15),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        # ASYNC ADDITION: shared async HTTP client for non-blocking LLM calls.
        # Constructed here (no I/O until first request) so the event loop is
        # not required at client construction time.
        self._async_client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(timeout_seconds, connect=15),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
        role_label: str = "agent",
    ) -> str:
        """Send a chat completion and return the assistant text.

        Returns the extracted text (prefers `content`, falls back to
        `reasoning_content` for reasoning models).
        """
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                start = time.time()
                resp = self._client.post("/chat/completions", json=payload)
                latency = time.time() - start

                if resp.status_code != 200:
                    raise LLMError(
                        f"HTTP {resp.status_code}: {resp.text[:300]}",
                        status_code=resp.status_code,
                        retryable=resp.status_code in (429, 500, 502, 503, 504),
                    )

                data = resp.json()
                choice = data.get("choices", [{}])[0]
                message = choice.get("message", {})

                # Prefer content; fall back to reasoning_content (Nemotron reasoning model)
                text = message.get("content") or message.get("reasoning_content") or ""

                # Usage tracking
                usage = data.get("usage", {})
                self.total_calls += 1
                self.total_prompt_tokens += int(usage.get("prompt_tokens", 0))
                self.total_completion_tokens += int(usage.get("completion_tokens", 0))
                self.total_latency_seconds += latency

                logger.debug(
                    "[LLM] %s call #%d (%.2fs) tokens=%s finish=%s",
                    role_label, self.total_calls, latency,
                    usage.get("total_tokens", 0), choice.get("finish_reason"),
                )
                return text.strip()

            except LLMError as exc:
                last_error = exc
                if not exc.retryable or attempt == self.max_retries:
                    break
                sleep_for = min(2 ** attempt, 10)
                logger.warning("[LLM] %s attempt %d failed: %s — retrying in %ds",
                               role_label, attempt, exc, sleep_for)
                time.sleep(sleep_for)
            except Exception as exc:  # network, parse, etc.
                last_error = exc
                if attempt == self.max_retries:
                    break
                sleep_for = min(2 ** attempt, 10)
                logger.warning("[LLM] %s attempt %d error: %s — retrying in %ds",
                               role_label, attempt, exc, sleep_for)
                time.sleep(sleep_for)

        raise LLMError(f"LLM call failed after {self.max_retries} attempts: {last_error}")

    # ASYNC ADDITION: non-blocking counterpart of chat() using httpx.AsyncClient.
    # Same payload, retry/backoff, and reasoning_content fallback logic as chat(),
    # but awaits I/O so the calling thread is not blocked.
    async def chat_async(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
        role_label: str = "agent",
    ) -> str:
        """Send a chat completion asynchronously and return the assistant text.

        Returns the extracted text (prefers `content`, falls back to
        `reasoning_content` for reasoning models). Does not block the thread.
        """
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.temperature,
            "max_tokens": max_tokens if max_tokens is not None else self.max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_error: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                start = time.time()
                resp = await self._async_client.post("/chat/completions", json=payload)
                latency = time.time() - start

                if resp.status_code != 200:
                    raise LLMError(
                        f"HTTP {resp.status_code}: {resp.text[:300]}",
                        status_code=resp.status_code,
                        retryable=resp.status_code in (429, 500, 502, 503, 504),
                    )

                data = resp.json()
                choice = data.get("choices", [{}])[0]
                message = choice.get("message", {})

                # Prefer content; fall back to reasoning_content (Nemotron reasoning model)
                text = message.get("content") or message.get("reasoning_content") or ""

                # Usage tracking
                usage = data.get("usage", {})
                self.total_calls += 1
                self.total_prompt_tokens += int(usage.get("prompt_tokens", 0))
                self.total_completion_tokens += int(usage.get("completion_tokens", 0))
                self.total_latency_seconds += latency

                logger.debug(
                    "[LLM] %s call #%d (%.2fs) tokens=%s finish=%s",
                    role_label, self.total_calls, latency,
                    usage.get("total_tokens", 0), choice.get("finish_reason"),
                )
                return text.strip()

            except LLMError as exc:
                last_error = exc
                if not exc.retryable or attempt == self.max_retries:
                    break
                sleep_for = min(2 ** attempt, 10)
                logger.warning("[LLM] %s attempt %d failed: %s — retrying in %ds",
                               role_label, attempt, exc, sleep_for)
                await asyncio.sleep(sleep_for)
            except Exception as exc:  # network, parse, etc.
                last_error = exc
                if attempt == self.max_retries:
                    break
                sleep_for = min(2 ** attempt, 10)
                logger.warning("[LLM] %s attempt %d error: %s — retrying in %ds",
                               role_label, attempt, exc, sleep_for)
                await asyncio.sleep(sleep_for)

        raise LLMError(f"LLM call failed after {self.max_retries} attempts: {last_error}")

    def usage(self) -> Dict[str, Any]:
        return {
            "calls": self.total_calls,
            "prompt_tokens": self.total_prompt_tokens,
            "completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_prompt_tokens + self.total_completion_tokens,
            "latency_seconds": round(self.total_latency_seconds, 2),
            "model": self.model,
        }

    def close(self) -> None:
        try:
            self._client.close()
        except Exception:
            pass
        # ASYNC ADDITION: the async client is released via aclose() (AsyncClient
        # has no sync close() in httpx 0.28.x); call it from an async context.

    # ASYNC ADDITION: async counterpart of close() for the async HTTP client.
    async def aclose(self) -> None:
        try:
            await self._async_client.aclose()
        except Exception:
            pass


class LLMError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, retryable: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
