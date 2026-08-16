import json
from typing import Any

import pytest

MESSAGES_URL = "https://api.anthropic.com/v1/messages"


@pytest.fixture(autouse=True)
def _fake_key(monkeypatch):
    """The SDK refuses to construct a client without a key. Tests never reach the network —
    respx intercepts every request — so the value only needs to exist."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-a-real-key")
    from support_agent.settings import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def message(
    *,
    content: list[dict[str, Any]],
    stop_reason: str = "end_turn",
    input_tokens: int = 100,
    output_tokens: int = 50,
) -> dict[str, Any]:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
    }


def text_block(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


def tool_use_block(name: str, payload: dict, block_id: str = "toolu_1") -> dict[str, Any]:
    return {"type": "tool_use", "id": block_id, "name": name, "input": payload}


def json_text_block(payload: dict) -> dict[str, Any]:
    return text_block(json.dumps(payload))
