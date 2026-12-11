
from unittest.mock import AsyncMock

import pytest

from app.agents import graph_builder


@pytest.mark.asyncio
async def test_graph_executes_selected_agents_before_synthesis(monkeypatch):
    execution_order = []

    async def mock_router(state):
        execution_order.append("router")

        return {
            "intent": "multi_agent",
            "selected_agents": ["sprint", "bug"],
            "clarification_required": False,
            "clarification_question": None,
        }

    async def mock_executor(state):
        executed = state.get("executed_agents", [])

        if "sprint" not in executed:
            execution_order.append("sprint")
            return {
                "executed_agents": ["sprint"],
                "agent_results": {"sprint": {"analysis": "Sprint result"}},
                "agent_status": {"sprint": "success"},
            }

        execution_order.append("bug")
        return {
            "executed_agents": ["bug"],
            "agent_results": {"bug": {"analysis": "Bug result"}},
            "agent_status": {"bug": "success"},
        }

    async def mock_synthesizer(state):
        execution_order.append("synthesizer")

        assert "sprint" in state["agent_results"]
        assert "bug" in state["agent_results"]

        return {
            "final_response": "Combined analysis completed."
        }

    monkeypatch.setattr(
        graph_builder,
        "intent_router_node",
        mock_router,
    )
    monkeypatch.setattr(
        graph_builder,
        "create_agent_executor_node",
        lambda db: mock_executor,
    )
    monkeypatch.setattr(
        graph_builder,
        "response_synthesizer_node",
        mock_synthesizer,
    )

    graph = graph_builder.create_agent_graph(None)

    result = await graph.ainvoke({
        "user_message": "Analyze sprint progress and bugs.",
        "selected_agents": [],
        "executed_agents": [],
        "agent_results": {},
        "agent_status": {},
        "agent_errors": {},
    })

    assert execution_order == [
        "router",
        "sprint",
        "bug",
        "synthesizer",
    ]
    assert result["final_response"] == (
        "Combined analysis completed."
    )


@pytest.mark.asyncio
async def test_general_request_bypasses_specialist_agents(monkeypatch):
    execution_order = []

    async def mock_router(state):
        execution_order.append("router")

        return {
            "intent": "general",
            "selected_agents": [],
            "clarification_required": False,
            "clarification_question": None,
        }

    async def mock_executor(state):
        execution_order.append("executor")
        return {}

    async def mock_synthesizer(state):
        execution_order.append("synthesizer")

        return {
            "final_response": "General response."
        }

    monkeypatch.setattr(
        graph_builder,
        "intent_router_node",
        mock_router,
    )
    monkeypatch.setattr(
        graph_builder,
        "create_agent_executor_node",
        lambda db: mock_executor,
    )
    monkeypatch.setattr(
        graph_builder,
        "response_synthesizer_node",
        mock_synthesizer,
    )

    graph = graph_builder.create_agent_graph(None)

    result = await graph.ainvoke({
        "user_message": "Hello!",
        "selected_agents": [],
        "executed_agents": [],
        "agent_results": {},
        "agent_status": {},
        "agent_errors": {},
    })

    assert execution_order == ["router", "synthesizer"]
    assert result["final_response"] == "General response."


@pytest.mark.asyncio
async def test_clarification_request_bypasses_specialist_agents(monkeypatch):
    execution_order = []

    async def mock_router(state):
        execution_order.append("router")

        return {
            "intent": "clarification_needed",
            "selected_agents": [],
            "clarification_required": True,
            "clarification_question": "Which project do you mean?",
        }

    async def mock_executor(state):
        execution_order.append("executor")
        return {}

    async def mock_synthesizer(state):
        execution_order.append("synthesizer")

        return {
            "final_response": "Which project do you mean?"
        }

    monkeypatch.setattr(
        graph_builder,
        "intent_router_node",
        mock_router,
    )
    monkeypatch.setattr(
        graph_builder,
        "create_agent_executor_node",
        lambda db: mock_executor,
    )
    monkeypatch.setattr(
        graph_builder,
        "response_synthesizer_node",
        mock_synthesizer,
    )

    graph = graph_builder.create_agent_graph(None)

    result = await graph.ainvoke({
        "user_message": "Analyze it.",
        "selected_agents": [],
        "executed_agents": [],
        "agent_results": {},
        "agent_status": {},
        "agent_errors": {},
    })

    assert execution_order == ["router", "synthesizer"]
    assert result["final_response"] == (
        "Which project do you mean?"
    )
