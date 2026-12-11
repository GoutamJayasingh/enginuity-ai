
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.agents import integration_agent


def setup_integration_mocks(monkeypatch, tool_loop):
    session = object()

    @asynccontextmanager
    async def mock_connect(parameters):
        yield session

    discover_tools = AsyncMock(return_value=[])
    run_tool_loop = AsyncMock(side_effect=tool_loop)

    monkeypatch.setattr(
        integration_agent,
        "get_mcp_server_parameters",
        lambda: {},
    )
    monkeypatch.setattr(
        integration_agent,
        "connect_to_mcp_server",
        mock_connect,
    )
    monkeypatch.setattr(
        integration_agent,
        "discover_mcp_tools",
        discover_tools,
    )
    monkeypatch.setattr(
        integration_agent,
        "convert_mcp_tools_to_groq_format",
        lambda tools: [],
    )
    monkeypatch.setattr(
        integration_agent,
        "run_tool_call_loop",
        run_tool_loop,
    )

    return session, discover_tools, run_tool_loop


@pytest.mark.asyncio
async def test_integration_agent_rejects_missing_user_context(
    monkeypatch,
):
    tool_loop = AsyncMock()
    session, discover_tools, run_tool_loop = (
        setup_integration_mocks(monkeypatch, tool_loop)
    )

    result = await integration_agent.integration_agent_node({
        "user_message": "Get my GitHub repositories.",
    })

    assert result["agent_status"]["integration"] == "failed"
    assert "Authenticated user context" in (
        result["agent_errors"]["integration"]
    )

    discover_tools.assert_not_awaited()
    run_tool_loop.assert_not_awaited()


@pytest.mark.asyncio
async def test_integration_agent_passes_authenticated_user_id(
    monkeypatch,
):
    async def successful_tool_loop(**kwargs):
        return (
            SimpleNamespace(
                content="Retrieved GitHub repository information."
            ),
            [],
        )

    session, discover_tools, run_tool_loop = (
        setup_integration_mocks(
            monkeypatch,
            successful_tool_loop,
        )
    )

    result = await integration_agent.integration_agent_node({
        "user_message": "Get my GitHub repositories.",
        "authenticated_user_id": 42,
        "conversation_history": [],
        "project_id": 1,
    })

    assert result["agent_status"]["integration"] == "completed"
    assert result["agent_results"]["integration"]["analysis"] == (
        "Retrieved GitHub repository information."
    )

    run_tool_loop.assert_awaited_once()

    call_kwargs = run_tool_loop.await_args.kwargs

    assert call_kwargs["authenticated_user_id"] == 42
    assert call_kwargs["session"] is session

    discover_tools.assert_awaited_once_with(session)


@pytest.mark.asyncio
async def test_integration_agent_blocks_calendar_permission_error(
    monkeypatch,
):
    async def blocked_tool_loop(**kwargs):
        raise PermissionError(
            "Calendar confirmation is required."
        )

    setup_integration_mocks(
        monkeypatch,
        blocked_tool_loop,
    )

    result = await integration_agent.integration_agent_node({
        "user_message": "Delete my calendar event.",
        "authenticated_user_id": 42,
        "conversation_history": [],
    })

    assert result["agent_status"]["integration"] == "blocked"

    analysis = result["agent_results"]["integration"]["analysis"]

    assert "explicit user confirmation" in analysis
    assert "not executed" in analysis


@pytest.mark.asyncio
async def test_integration_agent_isolates_unexpected_errors(
    monkeypatch,
):
    async def failing_tool_loop(**kwargs):
        raise RuntimeError("MCP connection failed.")

    setup_integration_mocks(
        monkeypatch,
        failing_tool_loop,
    )

    result = await integration_agent.integration_agent_node({
        "user_message": "Get my Jira issues.",
        "authenticated_user_id": 42,
        "conversation_history": [],
    })

    assert result["agent_status"]["integration"] == "failed"
    assert result["agent_errors"]["integration"] == (
        "MCP connection failed."
    )
