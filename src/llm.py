"""Thin LLM wrapper used by the agents.

Each agent has its own system prompt (no fine-tuning, unlike Self-RAG).
With LLM_PROVIDER=offline, :func:`enabled` is False and every agent falls back
to its deterministic implementation, so the project runs without API keys.
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass, field

from .config import settings


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    per_agent: dict[str, int] = field(default_factory=dict)

    @property
    def total(self) -> int:
        return self.prompt_tokens + self.completion_tokens


_local = threading.local()


def reset_usage() -> Usage:
    _local.usage = Usage()
    return _local.usage


def usage() -> Usage:
    if not hasattr(_local, "usage"):
        reset_usage()
    return _local.usage


def enabled() -> bool:
    return settings.llm_provider in {"openai", "anthropic"}


_clients: dict[str, object] = {}


def _openai():
    if "openai" not in _clients:
        from openai import OpenAI

        kwargs = {"api_key": settings.openai_api_key or "not-needed"}
        if settings.openai_base_url:
            kwargs["base_url"] = settings.openai_base_url
        _clients["openai"] = OpenAI(**kwargs)
    return _clients["openai"]


def _anthropic():
    if "anthropic" not in _clients:
        from anthropic import Anthropic

        _clients["anthropic"] = Anthropic(api_key=settings.anthropic_api_key)
    return _clients["anthropic"]


def chat(agent: str, system: str, user: str, max_tokens: int = 600) -> str:
    """Send one system+user turn and record token usage under ``agent``."""
    u = usage()
    if settings.llm_provider == "anthropic":
        resp = _anthropic().messages.create(
            model=settings.llm_model,
            system=system,
            messages=[{"role": "user", "content": user}],
            max_tokens=max_tokens,
            temperature=settings.llm_temperature,
        )
        out = "".join(getattr(b, "text", "") for b in resp.content)
        pt, ct = resp.usage.input_tokens, resp.usage.output_tokens
    elif settings.llm_provider == "openai":
        resp = _openai().chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=max_tokens,
            temperature=settings.llm_temperature,
        )
        out = resp.choices[0].message.content or ""
        pt = getattr(resp.usage, "prompt_tokens", 0) or 0
        ct = getattr(resp.usage, "completion_tokens", 0) or 0
    else:
        raise RuntimeError("LLM is disabled (LLM_PROVIDER=offline)")
    u.calls += 1
    u.prompt_tokens += pt
    u.completion_tokens += ct
    u.per_agent[agent] = u.per_agent.get(agent, 0) + pt + ct
    return out


def parse_json(text: str) -> dict:
    """Extract the first JSON object from an LLM reply."""
    match = re.search(r"\{.*\}", text, flags=re.S)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 characters per token) for offline reporting."""
    return max(1, len(text) // 4)
