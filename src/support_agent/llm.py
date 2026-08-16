"""The only module that talks to the Anthropic API.

There is no provider abstraction here on purpose: one implementation exists, so an interface
over it would have a single implementor and hide the retry and timeout policy that is the
actual reason this module is separate.
"""

import json
import time
from dataclasses import dataclass

import anthropic
from pydantic import BaseModel, ValidationError

from support_agent.settings import get_settings

# USD per million tokens, from the Anthropic pricing table as of 2026-08-16. Cost figures in
# RESULTS.md are computed from these, so a price change invalidates them rather than silently
# shifting them.
PRICING = {
    "claude-opus-5": (5.00, 25.00),
    "claude-sonnet-5": (3.00, 15.00),
    "claude-haiku-4-5": (1.00, 5.00),
}


@dataclass
class LLMResult:
    parsed: BaseModel | None
    text: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: float
    stop_reason: str | None


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    if model not in PRICING:
        raise KeyError(f"no price recorded for {model}; add it before reporting cost")
    per_in, per_out = PRICING[model]
    return input_tokens / 1e6 * per_in + output_tokens / 1e6 * per_out


def client() -> anthropic.AsyncAnthropic:
    settings = get_settings()
    return anthropic.AsyncAnthropic(
        api_key=settings.anthropic_api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )


async def structured[T: BaseModel](
    *,
    system: str,
    user: str,
    schema: type[T],
    model: str | None = None,
    max_tokens: int = 2048,
) -> LLMResult:
    """One call returning an instance of `schema`, or raising if the model's JSON is invalid.

    The schema is enforced server-side via output_config, so a malformed object means
    something is wrong with the schema itself rather than with this particular response —
    retrying would just spend money on the same failure.
    """
    settings = get_settings()
    model = model or settings.llm_model
    started = time.monotonic()

    response = await client().messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={
            "format": {
                "type": "json_schema",
                "schema": schema.model_json_schema(),
            }
        },
    )

    latency_ms = (time.monotonic() - started) * 1000
    text = next((b.text for b in response.content if b.type == "text"), "")

    # A refusal is a successful HTTP response with no usable content; reading content[0]
    # without checking stop_reason is the standard way this breaks in production.
    parsed: BaseModel | None = None
    if response.stop_reason != "refusal" and text:
        try:
            parsed = schema.model_validate(json.loads(text))
        except (json.JSONDecodeError, ValidationError) as exc:
            raise ValueError(f"model returned JSON that does not match {schema.__name__}") from exc

    return LLMResult(
        parsed=parsed,
        text=text,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        cost_usd=cost_usd(model, response.usage.input_tokens, response.usage.output_tokens),
        latency_ms=latency_ms,
        stop_reason=response.stop_reason,
    )
