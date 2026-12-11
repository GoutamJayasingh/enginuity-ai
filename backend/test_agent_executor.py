
from unittest.mock import AsyncMock

import pytest

from app.agents import agent_executor


def create_mock_executor(monkeypatch):
    sprint_node = AsyncMock(
        return_value={
            "agent_results": {"sprint": {"analysis": "Sprint analysis"}},
            "agent_status": {"sprint": "success"},
        }
    )

    bug_node = AsyncMock(
        return_value={
            "agent_results": {"bug": {"analysis": "Bug analysis"}},
            "agent_status": {"bug": "success"},
        }
    )

    meeting_node = AsyncMock(
        return_value={
            "agent_results": {"meeting": {"analysis": "Meeting analysis"}},
            "agent_status": {"meeting": "success"},
        }
    )

    registry = {
        "sprint": sprint_node,
        "bug": bug_node,
        "meeting": meeting_node,
        "planning": AsyncMock(return_value={}),
        "integration": AsyncMock(return_value={}),
    }

    monkeypatch.setattr(
        agent_executor,
        "create_agent_registry",
        lambda db: registry,
    )

    executor = agent_executor.create_agent_executor_node(None)

    return executor, registry


@pytest.mark.asyncio
async def test_executor_follows_approved_execution_order(monkeypatch):
    executor, registry = create_mock_executor(monkeypatch)

    result = await executor({
        "selected_agents": ["bug", "meeting", "sprint"],
        "executed_agents": [],
    })

    registry["sprint"].assert_awaited_once()
    registry["bug"].assert_not_awaited()
    registry["meeting"].assert_not_awaited()

    assert result["executed_agents"] == ["sprint"]


@pytest.mark.asyncio
async def test_executor_skips_already_executed_agents(monkeypatch):
    executor, registry = create_mock_executor(monkeypatch)

    result = await executor({
        "selected_agents": ["sprint", "bug", "meeting"],
        "executed_agents": ["sprint"],
    })

    registry["sprint"].assert_not_awaited()
    registry["bug"].assert_awaited_once()
    registry["meeting"].assert_not_awaited()

    assert result["executed_agents"] == ["bug"]


@pytest.mark.asyncio
async def test_executor_runs_only_one_agent_per_invocation(monkeypatch):
    executor, registry = create_mock_executor(monkeypatch)

    first_result = await executor({
        "selected_agents": ["sprint", "bug"],
        "executed_agents": [],
    })

    second_result = await executor({
        "selected_agents": ["sprint", "bug"],
        "executed_agents": first_result["executed_agents"],
    })

    assert first_result["executed_agents"] == ["sprint"]
    assert second_result["executed_agents"] == ["bug"]

    registry["sprint"].assert_awaited_once()
    registry["bug"].assert_awaited_once()


@pytest.mark.asyncio
async def test_executor_returns_agent_results_and_status(monkeypatch):
    executor, registry = create_mock_executor(monkeypatch)

    result = await executor({
        "selected_agents": ["sprint"],
        "executed_agents": [],
    })

    assert result["agent_results"]["sprint"]["analysis"] == (
        "Sprint analysis"
    )
    assert result["agent_status"]["sprint"] == "success"
    assert result["executed_agents"] == ["sprint"]


@pytest.mark.asyncio
async def test_executor_returns_empty_dict_when_no_agents_remain(monkeypatch):
    executor, registry = create_mock_executor(monkeypatch)

    result = await executor({
        "selected_agents": ["sprint"],
        "executed_agents": ["sprint"],
    })

    assert result == {}

    for node in registry.values():
        node.assert_not_awaited()
