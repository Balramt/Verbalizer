from __future__ import annotations

from dataclasses import dataclass
import os
import time
from typing import Any, Optional

from openai import OpenAI


@dataclass
class LLMResponse:
    content: str
    model: str
    latency_sec: float
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    finish_reason: Optional[str] = None
    reasoning_content: Optional[str] = None


class OpenAICompatLLMClient:
    """Adapter around OpenAI-compatible Chat Completions endpoints (Gemini, DICE vLLM)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        default_model: Optional[str] = None,
        timeout: float = 300.0,
        max_retries: int = 2,
    ) -> None:
        self.base_url = (base_url or os.getenv("LLM_BASE_URL") or "").strip()
        self.api_key = (api_key or os.getenv("LLM_API_KEY") or "").strip()
        self.default_model = (default_model or os.getenv("LLM_MODEL") or "").strip()

        if not self.base_url:
            raise ValueError("LLM_BASE_URL is not set. Add it to .env or pass base_url=...")
        if not self.api_key:
            raise ValueError("LLM_API_KEY is not set. Add it to .env or pass api_key=...")

        self._client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=timeout,
            max_retries=max_retries,
        )

    def list_models(self) -> list[str]:
        """Return sorted model IDs visible to the configured endpoint and token."""
        "This asks the server: Which models am I allowed to use? and returns their names in alphabetical order."

        resp = self._client.models.list()
        return sorted(model.id for model in resp.data)

    def generate(
        self,
        user_prompt: str,
        system_prompt: Optional[str] = None,
        *,
        model: Optional[str] = None,
        temperature: Optional[float] = 0.0,
        max_tokens: int = 512,
        reasoning_effort: Optional[str] = None,
        disable_thinking: bool = False,
        extra_body: Optional[dict[str, Any]] = None,
    ) -> LLMResponse:
        target_model = (model or self.default_model).strip()
        if not target_model:
            raise ValueError("No model specified. Set LLM_MODEL in .env or pass model=...")

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_prompt})

        request_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "max_tokens": max_tokens,
        }
        if temperature is not None:
            request_kwargs["temperature"] = temperature
        if reasoning_effort is not None:
            request_kwargs["reasoning_effort"] = reasoning_effort

        merged_extra: dict[str, Any] = {}
        if extra_body:
            for key, value in extra_body.items():
                merged_extra[key] = dict(value) if isinstance(value, dict) else value
        if disable_thinking:
            chat_kwargs = dict(merged_extra.get("chat_template_kwargs", {}))
            chat_kwargs["enable_thinking"] = False
            merged_extra["chat_template_kwargs"] = chat_kwargs
        if merged_extra:
            request_kwargs["extra_body"] = merged_extra

        start = time.perf_counter()
        resp = self._client.chat.completions.create(**request_kwargs)
        latency = time.perf_counter() - start

        choice = resp.choices[0]
        msg = choice.message
        content = (msg.content or "").strip()
        reasoning = getattr(msg, "reasoning_content", None)

        usage = getattr(resp, "usage", None)
        return LLMResponse(
            content=content,
            model=resp.model or target_model,
            latency_sec=latency,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            finish_reason=getattr(choice, "finish_reason", None),
            reasoning_content=reasoning,
        )