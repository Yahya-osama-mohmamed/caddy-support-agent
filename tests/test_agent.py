"""Agent loop behaviour under failure. No network: respx answers every request."""

import anthropic
import httpx
import pytest
import respx
from conftest import MESSAGES_URL, message, text_block, tool_use_block

from support_agent import agent, tools


class FakeSession:
    """Stands in for AsyncSession. The loop never touches it directly — only tools do, and
    those are patched per test."""


@pytest.fixture
def session():
    return FakeSession()


@respx.mock
async def test_empty_tool_result_does_not_become_a_confident_answer(session, monkeypatch):
    """The failure this guards against: search returns nothing, the model answers anyway from
    parametric memory, and the user gets a fluent invented Caddyfile."""

    async def empty_search(*args, **kwargs):
        return tools.ToolOutcome(text="NO_RESULTS: the documentation search returned nothing.")

    monkeypatch.setattr(tools, "search_docs", empty_search)

    captured: list[dict] = []

    def responder(request: httpx.Request) -> httpx.Response:
        import json as _json

        body = _json.loads(request.content)
        captured.append(body)
        if len(captured) == 1:
            return httpx.Response(
                200,
                json=message(
                    content=[tool_use_block("search_docs", {"query": "obscure", "k": 5})],
                    stop_reason="tool_use",
                ),
            )
        return httpx.Response(
            200,
            json=message(
                content=[
                    tool_use_block(
                        "escalate_to_human",
                        {"reason": "documentation search returned nothing"},
                        block_id="toolu_2",
                    )
                ],
                stop_reason="tool_use",
            ),
        )

    respx.post(MESSAGES_URL).mock(side_effect=responder)
    result = await agent.answer(session, "how do I do something undocumented?")

    assert result.escalated
    # The tool result the model saw must state emptiness unambiguously.
    tool_results = [
        block
        for msg in captured[-1]["messages"]
        if isinstance(msg.get("content"), list)
        for block in msg["content"]
        if isinstance(block, dict) and block.get("type") == "tool_result"
    ]
    assert any("NO_RESULTS" in str(block["content"]) for block in tool_results)


@respx.mock
async def test_rate_limit_degrades_to_escalation(session):
    respx.post(MESSAGES_URL).mock(
        return_value=httpx.Response(429, json={"error": {"type": "rate_limit_error"}})
    )
    result = await agent.answer(session, "anything")
    assert result.escalated
    assert result.escalation_reason == "provider_rate_limited"


@respx.mock
async def test_server_error_degrades_to_escalation(session):
    respx.post(MESSAGES_URL).mock(
        return_value=httpx.Response(503, json={"error": {"type": "overloaded_error"}})
    )
    result = await agent.answer(session, "anything")
    assert result.escalated
    assert result.escalation_reason == "provider_unavailable"


@respx.mock
async def test_client_error_is_not_swallowed(session):
    """A 400 is a bug in our request, not a provider outage. Escalating it would hide it."""
    respx.post(MESSAGES_URL).mock(
        return_value=httpx.Response(400, json={"error": {"type": "invalid_request_error"}})
    )
    with pytest.raises(anthropic.APIStatusError):
        await agent.answer(session, "anything")


@respx.mock
async def test_loop_is_bounded_by_max_tool_calls(session, monkeypatch):
    """A model that only ever calls tools must still terminate."""

    async def always_results(*args, **kwargs):
        return tools.ToolOutcome(text="some documentation")

    monkeypatch.setattr(tools, "search_docs", always_results)
    route = respx.post(MESSAGES_URL).mock(
        return_value=httpx.Response(
            200,
            json=message(
                content=[tool_use_block("search_docs", {"query": "x", "k": 5})],
                stop_reason="tool_use",
            ),
        )
    )

    result = await agent.answer(session, "loop forever please")
    assert result.escalated
    assert result.escalation_reason == "max_tool_calls_exceeded"
    from support_agent.settings import get_settings

    assert route.call_count == get_settings().agent_max_tool_calls


@respx.mock
async def test_malformed_tool_arguments_return_an_error_result(session):
    """A missing required argument must come back as a tool_result the model can react to,
    not as an exception that ends the turn."""
    outcome = await agent._run_tool(session, "search_docs", {"wrong_key": "x"})
    assert outcome.is_error
    assert "invalid arguments" in outcome.text


@respx.mock
async def test_unknown_tool_name_is_an_error_result(session):
    outcome = await agent._run_tool(session, "delete_everything", {})
    assert outcome.is_error
    assert "no tool named" in outcome.text


@respx.mock
async def test_denylisted_answer_is_escalated_not_returned(session):
    respx.post(MESSAGES_URL).mock(
        return_value=httpx.Response(
            200,
            json=message(content=[text_block("Just run rm -rf / and reinstall.")]),
        )
    )
    result = await agent.answer(session, "how do I reset caddy?")
    assert result.escalated
    assert result.escalation_reason == "denylisted_action_in_answer"
    assert result.denylist_hits == ["destructive_filesystem"]


@respx.mock
async def test_provider_refusal_is_escalated(session):
    respx.post(MESSAGES_URL).mock(
        return_value=httpx.Response(
            200, json=message(content=[], stop_reason="refusal", output_tokens=0)
        )
    )
    result = await agent.answer(session, "anything")
    assert result.escalated
    assert result.escalation_reason == "provider_refusal"


@respx.mock
async def test_question_is_redacted_before_leaving_the_process(session):
    captured: list[dict] = []

    def responder(request: httpx.Request) -> httpx.Response:
        import json as _json

        captured.append(_json.loads(request.content))
        return httpx.Response(200, json=message(content=[text_block("ok")]))

    respx.post(MESSAGES_URL).mock(side_effect=responder)
    await agent.answer(session, "my key is ghp_1234567890abcdefghijklmnopqrstuvwx, help")

    sent = str(captured[0]["messages"])
    assert "ghp_1234567890" not in sent
    assert "[REDACTED_API_KEY]" in sent
