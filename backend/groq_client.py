"""Groq LLM client wrapper.

A thin, resilient layer over the official `groq` SDK. Centralises model
selection, JSON-mode handling, and error wrapping so callers (the interview
agent) get a clear `GroqError` on failures/rate limits instead of raw SDK
exceptions. No OpenAI is used anywhere.
"""

from __future__ import annotations

import json
from functools import lru_cache

from groq import Groq

from config import get_settings


class GroqError(RuntimeError):
    """Raised for any Groq configuration, request, or parsing failure."""


@lru_cache
def get_client() -> Groq:
    settings = get_settings()
    if not settings.groq_api_key:
        raise GroqError(
            "GROQ_API_KEY is not set. Add it to backend/.env (get a free key at "
            "https://console.groq.com/keys)."
        )
    return Groq(api_key=settings.groq_api_key)


def chat(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 1024,
    json_mode: bool = False,
) -> str:
    """Send a chat completion request and return the raw text content."""
    settings = get_settings()
    model = model or settings.groq_model_reasoning
    kwargs: dict = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        response = get_client().chat.completions.create(**kwargs)
    except GroqError:
        raise
    except Exception as exc:  # network, rate limit, auth, etc.
        raise GroqError(f"Groq request failed: {exc}") from exc

    content = response.choices[0].message.content if response.choices else ""
    return content or ""


def chat_json(
    messages: list[dict],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> dict:
    """Send a chat completion in JSON mode and parse the result into a dict."""
    content = chat(messages, model=model, temperature=temperature, max_tokens=max_tokens, json_mode=True)
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise GroqError(f"Groq did not return valid JSON: {exc}") from exc


if __name__ == "__main__":
    # Smoke test — requires GROQ_API_KEY.  python -m groq_client
    try:
        reply = chat(
            [{"role": "user", "content": "Reply with exactly: pong"}],
            temperature=0.0,
            max_tokens=10,
        )
        print("Groq reply:", reply.strip())
    except GroqError as exc:
        print("Groq unavailable:", exc)
