
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm_service import generate_llm_response


@pytest.mark.asyncio
async def test_generate_llm_response():

    mock_response = MagicMock()

    mock_client = MagicMock()

    mock_client.chat.completions.create = AsyncMock(
        return_value=mock_response
    )

    messages = [
        {
            "role": "user",
            "content": "Hello Enginuity-AI",
        }
    ]

    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_server_status",
                "description": "Check MCP server status.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        }
    ]

    with patch(
        "app.services.llm_service.get_async_groq_client",
        return_value=mock_client,
    ):

        response = await generate_llm_response(
            messages=messages,
            tools=tools,
        )

    assert response is mock_response

    mock_client.chat.completions.create.assert_awaited_once()

    request = mock_client.chat.completions.create.await_args.kwargs

    assert request["messages"] == messages
    assert request["tools"] == tools
    assert request["tool_choice"] == "auto"

    print("LLM Service test passed!")
