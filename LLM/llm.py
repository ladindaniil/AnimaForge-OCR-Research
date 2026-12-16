"""Qwen3-based OCR post-processing client.

The server is expected to expose an OpenAI-compatible Chat Completions API.
Connection settings are read from the environment so the same module works in
the web backend, the CLI scripts, and local experiments.

Environment variables:
    LLM_BASE_URL          default: http://192.168.1.108:8080/v1
    LLM_MODEL             default: Qwen/Qwen3-8B
    LLM_API_KEY           default: EMPTY
    LLM_TIMEOUT_SECONDS   default: 60
    LLM_TEMPERATURE       default: 0.3
    LLM_MAX_RETRIES       default: 1
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from typing import Sequence

from openai import OpenAI

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "http://192.168.1.108:8080/v1"
DEFAULT_MODEL = "Qwen/Qwen3-8B"
DEFAULT_API_KEY = "EMPTY"
DEFAULT_TIMEOUT_SECONDS = 60.0
DEFAULT_TEMPERATURE = 0.3
DEFAULT_MAX_RETRIES = 1

SYSTEM_PROMPT = """You are an OCR post-processing engine. Correct errors in the text produced by an OCR system.
The input contains OCR text lines, one per line. Output exactly the same number of corrected lines, one per line, in the same order.
Do not add explanations, labels, quotes, or extra lines. Keep the original language and meaning."""

_THINK_RE = re.compile(r"<think>.*?</think>", re.IGNORECASE | re.DOTALL)
_FENCE_RE = re.compile(r"^```[a-zA-Z0-9_-]*\s*|\s*```$")

_client: OpenAI | None = None
_client_config: tuple[str, str, float, int] | None = None
_client_lock = threading.Lock()


class LLMPostprocessError(RuntimeError):
    """Raised when the LLM server request or its response cannot be used."""


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        logger.warning("Invalid %s=%r; using %s", name, raw, default)
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("Invalid %s=%r; using %s", name, raw, default)
        return default


def _get_client() -> OpenAI:
    """Create and cache the OpenAI-compatible client for the current settings."""
    global _client, _client_config

    config = (
        os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL),
        os.getenv("LLM_API_KEY", DEFAULT_API_KEY),
        _env_float("LLM_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS),
        _env_int("LLM_MAX_RETRIES", DEFAULT_MAX_RETRIES),
    )
    with _client_lock:
        if _client is None or _client_config != config:
            base_url, api_key, timeout, max_retries = config
            _client = OpenAI(
                base_url=base_url,
                api_key=api_key,
                timeout=timeout,
                max_retries=max_retries,
            )
            _client_config = config
        return _client


def _normalise_inputs(preds: Sequence[str | tuple[str, float]] | str) -> list[str]:
    """Accept a single string, OCR strings, or (text, confidence) tuples."""
    if isinstance(preds, str):
        return [preds]

    texts: list[str] = []
    for item in preds:
        if isinstance(item, (tuple, list)) and item:
            texts.append(str(item[0]))
        else:
            texts.append(str(item))
    return texts


def _strip_wrapping_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'`":
        return value[1:-1].strip()
    return value


def _parse_response(answer: str, expected_count: int) -> list[str]:
    """Turn the model response into the requested number of corrected lines."""
    cleaned = _THINK_RE.sub("", answer or "").strip()
    cleaned = _FENCE_RE.sub("", cleaned).strip()

    # Some models return a JSON array even when asked for plain lines.
    try:
        parsed = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError):
        parsed = None
    if isinstance(parsed, list) and all(isinstance(item, str) for item in parsed):
        lines = [item.strip() for item in parsed]
    elif isinstance(parsed, str):
        lines = [parsed.strip()]
    else:
        lines = [line.strip() for line in cleaned.splitlines() if line.strip()]

    if expected_count == 1:
        if not lines:
            raise LLMPostprocessError("The LLM returned an empty response.")
        # Reasoning models can prepend explanations; the final line is the answer.
        return [_strip_wrapping_quotes(lines[-1])]

    if len(lines) != expected_count:
        raise LLMPostprocessError(
            f"The LLM returned {len(lines)} lines for {expected_count} inputs."
        )
    return [_strip_wrapping_quotes(line) for line in lines]


def llm_batch_correction(
    preds: Sequence[str | tuple[str, float]] | str,
) -> list[str]:
    """Correct OCR text with Qwen via the OpenAI-compatible server.

    Args:
        preds: one OCR string, or a sequence of OCR strings or
            ``(text, confidence)`` tuples.

    Returns:
        Corrected strings, one for each input, in the same order.
    """
    texts = _normalise_inputs(preds)
    if not texts:
        return []

    client = _get_client()
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)
    temperature = _env_float("LLM_TEMPERATURE", DEFAULT_TEMPERATURE)

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": "\n".join(texts)},
            ],
            temperature=temperature,
        )
    except Exception as exc:
        raise LLMPostprocessError(f"LLM request failed: {exc}") from exc

    choices = getattr(response, "choices", None) or []
    if not choices:
        raise LLMPostprocessError("The LLM returned no choices.")
    content = getattr(choices[0].message, "content", None)
    if isinstance(content, list):
        content = "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    if not isinstance(content, str):
        raise LLMPostprocessError("The LLM returned an empty message.")

    logger.debug("LLM raw response: %s", content)
    return _parse_response(content, len(texts))


def correct_text(text: str) -> str:
    """Correct one OCR text line and return the corrected string."""
    if not text or not text.strip():
        return text
    return llm_batch_correction([text])[0]
