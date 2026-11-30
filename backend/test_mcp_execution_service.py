
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.mcp_execution_service import (
    execute_secured_mcp_tool,
)

from unittest.mock import AsyncMock, MagicMock, call

from app.services.mcp_execution_service import (
    execute_mcp_tool_calls,
)

@pytest.mark.asyncio
async def test_owner_id_injected_before_execution():

    session = MagicMock()
    mock_result = {"success": True}

    with patch(
        "app.services.mcp_execution_service.execute_mcp_tool",
        new_callable=AsyncMock,
        return_value=mock_result,
    ) as mock_execute:

        result = await execute_secured_mcp_tool(
            session=session,
            tool_name="get_project_details",
            arguments={"project_id": 5, "owner_id": 999},
            authenticated_user_id=12,
        )

    assert result == mock_result

    mock_execute.assert_awaited_once_with(
        session=session,
        tool_name="get_project_details",
        arguments={
            "project_id": 5,
            "owner_id": 12,
        },
    )


@pytest.mark.asyncio
async def test_calendar_mutation_blocked_without_confirmation():

    session = MagicMock()

    with patch(
        "app.services.mcp_execution_service.execute_mcp_tool",
        new_callable=AsyncMock,
    ) as mock_execute:

        with pytest.raises(PermissionError):

            await execute_secured_mcp_tool(
                session=session,
                tool_name="delete_google_calendar_event",
                arguments={"event_id": "test-event"},
                authenticated_user_id=12,
                user_confirmed=False,
            )

        mock_execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_read_only_tool_executes_without_confirmation():

    session = MagicMock()
    mock_result = {"success": True}

    with patch(
        "app.services.mcp_execution_service.execute_mcp_tool",
        new_callable=AsyncMock,
        return_value=mock_result,
    ) as mock_execute:

        result = await execute_secured_mcp_tool(
            session=session,
            tool_name="get_server_status",
            arguments={},
            authenticated_user_id=12,
        )

    assert result == mock_result
    mock_execute.assert_awaited_once()


import json


@pytest.mark.asyncio
async def test_execute_multiple_mcp_tool_calls(monkeypatch):

    mock_execute = AsyncMock(
        side_effect=[
            {"project_id": 5, "name": "Enginuity-AI"},
            {"status": "success"},
        ]
    )

    monkeypatch.setattr(
        "app.services.mcp_execution_service.execute_mcp_tool",
        mock_execute,
    )

    session = MagicMock()

    tool_calls = [
        {
            "id": "call_123",
            "name": "get_project_details",
            "arguments": {"project_id": 5},
        },
        {
            "id": "call_456",
            "name": "get_server_status",
            "arguments": {},
        },
    ]

    result = await execute_mcp_tool_calls(
        session=session,
        tool_calls=tool_calls,
        authenticated_user_id=10,
    )

    assert len(result) == 2

    assert result[0]["role"] == "tool"
    assert result[0]["tool_call_id"] == "call_123"
    assert json.loads(result[0]["content"]) == {
        "project_id": 5,
        "name": "Enginuity-AI",
    }

    assert result[1]["role"] == "tool"
    assert result[1]["tool_call_id"] == "call_456"
    assert json.loads(result[1]["content"]) == {
        "status": "success",
    }

    assert mock_execute.await_count == 2

    assert mock_execute.await_args_list == [
        call(
            session=session,
            tool_name="get_project_details",
            arguments={
                "project_id": 5,
                "owner_id": 10,
            },
        ),
        call(
            session=session,
            tool_name="get_server_status",
            arguments={},
        ),
    ]


@pytest.mark.asyncio
async def test_calendar_mutation_blocked_in_tool_call_handler(
    monkeypatch,
):

    mock_execute = AsyncMock()

    monkeypatch.setattr(
        "app.services.mcp_execution_service.execute_mcp_tool",
        mock_execute,
    )

    session = MagicMock()

    tool_calls = [
        {
            "id": "call_789",
            "name": "delete_google_calendar_event",
            "arguments": {},
        }
    ]

    with pytest.raises(PermissionError):
        await execute_mcp_tool_calls(
            session=session,
            tool_calls=tool_calls,
            authenticated_user_id=10,
        )

    mock_execute.assert_not_awaited()

