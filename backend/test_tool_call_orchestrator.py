
import pytest

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

from app.services.tool_call_orchestrator import (
    run_tool_call_loop,
)


def create_assistant_message(content=None, tool_calls=None):
    message_data = {
        "role": "assistant",
        "content": content,
    }

    if tool_calls:
        message_data["tool_calls"] = tool_calls

    message = MagicMock()
    message.model_dump.return_value = message_data
    message.tool_calls = tool_calls
    message.content = content

    return message


def create_groq_response(message):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(message=message)
        ]
    )


@pytest.mark.asyncio
async def test_complete_tool_call_cycle(monkeypatch):

    tool_calls = [
        {
            "id": "call_123",
            "type": "function",
            "function": {
                "name": "get_project_details",
                "arguments": '{"project_id": 5}',
            },
        }
    ]

    first_message = create_assistant_message(
        tool_calls=tool_calls
    )

    final_message = create_assistant_message(
        content="Enginuity-AI is an active project."
    )

    mock_generate = AsyncMock(
        side_effect=[
            create_groq_response(first_message),
            create_groq_response(final_message),
        ]
    )

    mock_execute = AsyncMock(
        return_value=[
            {
                "role": "tool",
                "tool_call_id": "call_123",
                "content": '{"project_id": 5}',
            }
        ]
    )

    monkeypatch.setattr(
        "app.services.tool_call_orchestrator.generate_llm_response",
        mock_generate,
    )

    monkeypatch.setattr(
        "app.services.tool_call_orchestrator.execute_mcp_tool_calls",
        mock_execute,
    )

    messages = [
        {"role": "user", "content": "Show project 5"}
    ]

    session = MagicMock()
    tools = [{"type": "function"}]

    assistant_response, updated_messages = (
        await run_tool_call_loop(
            messages=messages,
            tools=tools,
            session=session,
            authenticated_user_id=10,
        )
    )

    assert assistant_response.content == (
        "Enginuity-AI is an active project."
    )

    assert mock_generate.await_count == 2
    mock_execute.assert_awaited_once()

    assert updated_messages[1]["role"] == "assistant"
    assert updated_messages[1]["tool_calls"][0]["id"] == "call_123"

    assert updated_messages[2]["role"] == "tool"
    assert updated_messages[2]["tool_call_id"] == "call_123"

    assert updated_messages[3]["role"] == "assistant"
    assert updated_messages[3]["content"] == (
        "Enginuity-AI is an active project."
    )


@pytest.mark.asyncio
async def test_final_response_without_tool_calls(monkeypatch):

    final_message = create_assistant_message(
        content="Here is your project summary."
    )

    mock_generate = AsyncMock(
        return_value=create_groq_response(final_message)
    )

    mock_execute = AsyncMock()

    monkeypatch.setattr(
        "app.services.tool_call_orchestrator.generate_llm_response",
        mock_generate,
    )

    monkeypatch.setattr(
        "app.services.tool_call_orchestrator.execute_mcp_tool_calls",
        mock_execute,
    )

    messages = [
        {"role": "user", "content": "Summarize my project"}
    ]

    assistant_response, updated_messages = (
        await run_tool_call_loop(
            messages=messages,
            tools=[],
            session=MagicMock(),
            authenticated_user_id=10,
        )
    )

    assert assistant_response.content == (
        "Here is your project summary."
    )

    mock_generate.assert_awaited_once()
    mock_execute.assert_not_awaited()

    assert updated_messages[-1] == {
        "role": "assistant",
        "content": "Here is your project summary.",
    }


@pytest.mark.asyncio
async def test_maximum_iterations_exceeded(monkeypatch):

    tool_calls = [
        {
            "id": "call_123",
            "type": "function",
            "function": {
                "name": "get_project_details",
                "arguments": '{"project_id": 5}',
            },
        }
    ]

    assistant_message = create_assistant_message(
        tool_calls=tool_calls
    )

    mock_generate = AsyncMock(
        return_value=create_groq_response(assistant_message)
    )

    mock_execute = AsyncMock(return_value=[])

    monkeypatch.setattr(
        "app.services.tool_call_orchestrator.generate_llm_response",
        mock_generate,
    )

    monkeypatch.setattr(
        "app.services.tool_call_orchestrator.execute_mcp_tool_calls",
        mock_execute,
    )

    with pytest.raises(
        RuntimeError,
        match="Maximum tool-calling iterations exceeded",
    ):
        await run_tool_call_loop(
            messages=[],
            tools=[],
            session=MagicMock(),
            authenticated_user_id=10,
            max_iterations=1,
        )

    mock_generate.assert_awaited_once()
    mock_execute.assert_awaited_once()
