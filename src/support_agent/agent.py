"""The bounded agent loop.

Three limits end a turn: tool calls, wall clock, and cost. Whichever trips first ends the
turn with an escalation rather than a partial answer, because a support queue can absorb an
escalation and cannot absorb a loop that never returns.
"""

import asyncio
import time
from dataclasses import dataclass, field

import anthropic
from sqlalchemy.ext.asyncio import AsyncSession

from support_agent import guards, prompts, tools
from support_agent.llm import client, cost_usd
from support_agent.settings import get_settings


@dataclass
class AgentResult:
    answer: str
    escalated: bool
    escalation_reason: str | None
    tool_calls: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    injection_flags: list[str] = field(default_factory=list)
    denylist_hits: list[str] = field(default_factory=list)
    sensitive_hits: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    stop_reason: str | None = None
    prompt_revision: str | None = None


async def _run_tool(session: AsyncSession, name: str, args: dict) -> tools.ToolOutcome:
    """Every failure mode is a value: unknown tool, bad arguments, and empty results all
    come back as text the model can act on rather than as an exception that kills the turn."""
    try:
        match name:
            case "search_docs":
                return await tools.search_docs(session, args["query"], int(args.get("k", 5)))
            case "search_issues":
                return await tools.search_issues(session, args["query"], int(args.get("k", 3)))
            case "get_version_info":
                return tools.get_version_info(args["version"])
            case "escalate_to_human":
                return tools.escalate_to_human(args["reason"])
            case _:
                return tools.ToolOutcome(text=f"ERROR: no tool named {name!r}.", is_error=True)
    except (KeyError, TypeError, ValueError) as exc:
        return tools.ToolOutcome(text=f"ERROR: invalid arguments for {name}: {exc}", is_error=True)
    except TimeoutError:
        return tools.ToolOutcome(text=f"ERROR: {name} timed out.", is_error=True)


async def answer(session: AsyncSession, question: str) -> AgentResult:
    settings = get_settings()
    started = time.monotonic()
    redaction = guards.redact(question)

    messages: list[dict] = [{"role": "user", "content": redaction.text}]
    result = AgentResult(answer="", escalated=False, escalation_reason=None)
    api = client()

    for _ in range(settings.agent_max_tool_calls):
        if time.monotonic() - started > settings.agent_max_wall_seconds:
            return _bail(result, started, "wall_clock_exceeded")
        if result.cost_usd > settings.max_cost_per_request_usd:
            return _bail(result, started, "cost_cap_exceeded")

        try:
            response = await api.messages.create(
                model=settings.llm_model,
                max_tokens=4096,
                system=prompts.load("answer"),
                messages=messages,
                tools=tools.TOOL_DEFINITIONS,
            )
        except anthropic.RateLimitError:
            # Degrade rather than fail: the queue gets a human-handled ticket, not a 500.
            return _bail(result, started, "provider_rate_limited")
        except anthropic.APITimeoutError:
            return _bail(result, started, "provider_timeout")
        except anthropic.APIStatusError as exc:
            if exc.status_code >= 500:
                return _bail(result, started, "provider_unavailable")
            raise

        result.input_tokens += response.usage.input_tokens
        result.output_tokens += response.usage.output_tokens
        result.cost_usd = cost_usd(settings.llm_model, result.input_tokens, result.output_tokens)
        result.stop_reason = response.stop_reason

        if response.stop_reason == "refusal":
            return _bail(result, started, "provider_refusal")

        text = "".join(b.text for b in response.content if b.type == "text")
        tool_uses = [b for b in response.content if b.type == "tool_use"]

        if not tool_uses:
            result.answer = text
            result.latency_ms = (time.monotonic() - started) * 1000
            result.prompt_revision = prompts.revision("answer")
            result.denylist_hits = guards.check_denylist(text)
            result.sensitive_hits = guards.check_sensitive(text)
            if result.denylist_hits:
                return _bail(result, started, "denylisted_action_in_answer")
            return result

        messages.append({"role": "assistant", "content": response.content})

        # Independent tool calls run concurrently; the model routinely asks for a docs search
        # and an issue search together, and running them in sequence doubles the wait.
        outcomes = await asyncio.gather(*(_run_tool(session, b.name, b.input) for b in tool_uses))

        tool_results = []
        for block, outcome in zip(tool_uses, outcomes, strict=True):
            result.tool_calls.append(block.name)
            result.citations.extend(outcome.citations)
            result.injection_flags.extend(outcome.injection_flags)
            if outcome.escalated:
                result.answer = outcome.text
                return _bail(result, started, block.input.get("reason", "model_escalated"))
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": outcome.text,
                    "is_error": outcome.is_error,
                }
            )
        messages.append({"role": "user", "content": tool_results})

    return _bail(result, started, "max_tool_calls_exceeded")


def _bail(result: AgentResult, started: float, reason: str) -> AgentResult:
    result.escalated = True
    result.escalation_reason = reason
    result.latency_ms = (time.monotonic() - started) * 1000
    result.prompt_revision = prompts.revision("answer")
    if not result.answer:
        result.answer = "This ticket needs a human. " + reason.replace("_", " ") + "."
    result.injection_flags = sorted(set(result.injection_flags))
    result.citations = list(dict.fromkeys(result.citations))
    return result
