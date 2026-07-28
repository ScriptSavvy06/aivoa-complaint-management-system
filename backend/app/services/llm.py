"""Groq LLM access, wrapped so the agent nodes never see raw model quirks.

Two things this module exists to solve:

1. **Model routing.** gemma2-9b-it is the workhorse (fast, cheap, good at
   pulling fields out of text). llama-3.3-70b-versatile is reserved for the
   calls that need judgement and a bigger context window -- risk scoring, root
   cause, CAPA, and the copilot. Calling the 70B for every field extraction
   would be slower and no more accurate.

2. **JSON that is actually JSON.** Small instruct models wrap objects in prose
   or code fences, and gemma2 does not reliably honour Groq's `json_object`
   response format. `chat_json` therefore degrades gracefully: native JSON mode
   -> brace-balanced extraction -> one repair round-trip -> give up loudly.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from app.config import settings

logger = logging.getLogger(__name__)

Tier = Literal["fast", "heavy"]

_clients: dict[tuple[str, float, bool], ChatGroq] = {}


class LLMUnavailable(RuntimeError):
    """Raised when Groq cannot be reached or no API key is configured."""


def model_for(tier: Tier) -> str:
    return settings.groq_model_heavy if tier == "heavy" else settings.groq_model_fast


def _client(model: str, temperature: float, json_mode: bool) -> ChatGroq:
    key = (model, temperature, json_mode)
    if key not in _clients:
        if not settings.groq_api_key or settings.groq_api_key.startswith("gsk_replace"):
            raise LLMUnavailable(
                "GROQ_API_KEY is not set. Copy backend/.env.example to "
                "backend/.env and add a key from https://console.groq.com/keys"
            )
        kwargs: dict[str, Any] = {}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        _clients[key] = ChatGroq(
            model=model,
            temperature=temperature,
            api_key=settings.groq_api_key,
            max_retries=2,
            timeout=60,
            model_kwargs=kwargs,
        )
    return _clients[key]


def chat(
    system: str,
    user: str,
    tier: Tier = "fast",
    temperature: float = 0.1,
    json_mode: bool = False,
) -> tuple[str, str, int]:
    """Single-turn completion. Returns (text, model_name, latency_ms)."""
    model = model_for(tier)
    started = time.perf_counter()
    try:
        client = _client(model, temperature, json_mode)
        response = client.invoke(
            [SystemMessage(content=system), HumanMessage(content=user)]
        )
    except LLMUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 -- surfaced to the UI as an error event
        if json_mode:
            # Some models reject response_format outright; retry without it and
            # rely on prompt discipline plus the extractor below.
            logger.warning("json_mode rejected by %s (%s); retrying plain", model, exc)
            return chat(system, user, tier, temperature, json_mode=False)
        raise LLMUnavailable(f"Groq call to {model} failed: {exc}") from exc

    latency = int((time.perf_counter() - started) * 1000)
    text = response.content if isinstance(response.content, str) else str(response.content)
    return text.strip(), model, latency


# --------------------------------------------------------------------------
# JSON handling
# --------------------------------------------------------------------------
def extract_json_object(raw: str) -> dict[str, Any] | None:
    """Pull the first balanced JSON object out of arbitrary model output.

    Walks the string tracking brace depth while ignoring braces inside string
    literals, which a naive `raw.find('{')` / `raw.rfind('}')` slice gets wrong
    as soon as the description field itself contains a brace.
    """
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```")[1] if len(text.split("```")) > 1 else text
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]

    start = text.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start : i + 1])
                except json.JSONDecodeError:
                    return None
    return None


def chat_json(
    system: str,
    user: str,
    tier: Tier = "fast",
    temperature: float = 0.0,
) -> tuple[dict[str, Any], str, int]:
    """Completion constrained to a JSON object. Returns (obj, model, latency_ms)."""
    system_json = (
        f"{system}\n\n"
        "Respond with a single valid JSON object and nothing else. "
        "No prose, no markdown fences, no trailing commentary. "
        "Use null for anything you cannot determine -- never guess, and never "
        "invent a placeholder value."
    )

    raw, model, latency = chat(system_json, user, tier, temperature, json_mode=True)
    parsed = extract_json_object(raw)
    if parsed is not None:
        return parsed, model, latency

    # One repair attempt: hand the malformed output back and ask for JSON only.
    logger.warning("Malformed JSON from %s; attempting repair", model)
    repaired, model2, latency2 = chat(
        "You convert malformed output into strict JSON. Output only the JSON object.",
        f"Convert this into a single valid JSON object:\n\n{raw}",
        tier="fast",
        temperature=0.0,
        json_mode=True,
    )
    parsed = extract_json_object(repaired)
    if parsed is not None:
        return parsed, model2, latency + latency2

    raise LLMUnavailable(
        f"{model} did not return parseable JSON after a repair attempt."
    )
