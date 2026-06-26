"""Groq LLM client with model fallback chain."""
from __future__ import annotations

import os
import sys
from typing import Any

from .config import GROQ_FALLBACK_MODELS

# ── Fallback configuration ────────────────────────────────────────────────────

_fallback_enabled: bool = True


def set_fallback_enabled(enabled: bool) -> None:
    global _fallback_enabled
    _fallback_enabled = enabled


def _parse_fallback_models_from_env() -> list[str] | None:
    raw = os.environ.get("GROQ_FALLBACK_MODELS", "").strip()
    if not raw:
        return None
    return [m.strip() for m in raw.split(",") if m.strip()]


def _fallback_models_list() -> list[str]:
    override = _parse_fallback_models_from_env()
    if override is not None:
        return override
    return list(GROQ_FALLBACK_MODELS)


def _model_chain(primary: str) -> list[str]:
    if not _fallback_enabled:
        return [primary]
    chain: list[str] = [primary]
    seen = {primary}
    for m in _fallback_models_list():
        if m not in seen:
            chain.append(m)
            seen.add(m)
    return chain


def _should_fallback(exc: BaseException) -> bool:
    msg = str(exc).lower()
    keywords = (
        "rate_limit",
        "rate limit",
        "tokens",
        "too large",
        "tpm",
        "token limit",
        "model not found",
        "decommissioned",
    )
    if any(k in msg for k in keywords):
        return True
    if "413" in str(exc) or "429" in str(exc) or "502" in str(exc) or "503" in str(exc):
        return True
    try:
        from groq import APIStatusError

        if isinstance(exc, APIStatusError):
            code = getattr(exc, "status_code", None)
            if code in (413, 429, 502, 503):
                return True
    except ImportError:
        pass
    return False


# ── Public LLM API ────────────────────────────────────────────────────────────

def ask_llm(
    messages: list[Any],
    *,
    model: str,
    temperature: float,
) -> str:
    from langchain_groq import ChatGroq

    chain = _model_chain(model)
    last_exc: BaseException | None = None
    for i, m in enumerate(chain):
        try:
            llm = ChatGroq(model=m, temperature=temperature)
            response = llm.invoke(messages)
            text = getattr(response, "content", str(response))
            return text.strip() if isinstance(text, str) else str(text).strip()
        except BaseException as exc:
            last_exc = exc
            if i + 1 < len(chain) and _should_fallback(exc):
                nxt = chain[i + 1]
                print(
                    f"Groq model {m} failed ({exc}), trying {nxt}...",
                    file=sys.stderr,
                )
                continue
            raise
    assert last_exc is not None
    raise last_exc


def ask_structured(
    messages: list[Any],
    *,
    model: str,
    schema: type,
    temperature: float = 0,
    allow_fallback: bool = True,
) -> Any:
    from langchain_groq import ChatGroq

    chain = _model_chain(model) if allow_fallback else [model]
    last_exc: BaseException | None = None
    for i, m in enumerate(chain):
        try:
            llm = ChatGroq(model=m, temperature=temperature)
            structured = llm.with_structured_output(schema)
            return structured.invoke(messages)
        except BaseException as exc:
            last_exc = exc
            if i + 1 < len(chain) and _should_fallback(exc):
                nxt = chain[i + 1]
                print(
                    f"Groq model {m} failed ({exc}), trying {nxt}...",
                    file=sys.stderr,
                )
                continue
            raise
    assert last_exc is not None
    raise last_exc
