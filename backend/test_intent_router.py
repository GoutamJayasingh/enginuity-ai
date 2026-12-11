
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.agents import intent_router


def valid_router_output(**overrides):
    data = {
        "intent": "sprint_analysis",
        "selected_agents": ["sprint"],
        "clarification_required": False,
        "clarification_question": None,
    }
    data.update(overrides)
    return data


def test_validate_single_agent_intent():
    result = intent_router.validate_router_output(
        valid_router_output()
    )

    assert result["intent"] == "sprint_analysis"
    assert result["selected_agents"] == ["sprint"]


def test_validate_multi_agent_intent():
    result = intent_router.validate_router_output(
        valid_router_output(
            intent="multi_agent",
            selected_agents=["sprint", "bug"],
        )
    )

    assert result["selected_agents"] == ["sprint", "bug"]


def test_validate_general_intent():
    result = intent_router.validate_router_output(
        valid_router_output(
            intent="general",
            selected_agents=[],
        )
    )

    assert result["intent"] == "general"
    assert result["selected_agents"] == []


def test_validate_clarification_intent():
    result = intent_router.validate_router_output(
        valid_router_output(
            intent="clarification_needed",
            selected_agents=[],
            clarification_required=True,
            clarification_question="Which project do you mean?",
        )
    )

    assert result["clarification_required"] is True
    assert result["clarification_question"] == (
        "Which project do you mean?"
    )


def test_reject_unsupported_agent():
    with pytest.raises(ValueError):
        intent_router.validate_router_output(
            valid_router_output(
                selected_agents=["unknown"]
            )
        )


def test_reject_duplicate_agents():
    with pytest.raises(ValueError):
        intent_router.validate_router_output(
            valid_router_output(
                intent="multi_agent",
                selected_agents=["sprint", "sprint"],
            )
        )


def test_reject_multi_agent_with_only_one_agent():
    with pytest.raises(ValueError):
        intent_router.validate_router_output(
            valid_router_output(
                intent="multi_agent",
                selected_agents=["sprint"],
            )
        )


def test_reject_mismatched_intent_and_agent():
    with pytest.raises(ValueError):
        intent_router.validate_router_output(
            valid_router_output(
                selected_agents=["bug"]
            )
        )


@pytest.mark.asyncio
async def test_route_user_intent_uses_groq_response(monkeypatch):
    router_response = valid_router_output()

    mock_generate = AsyncMock(
        return_value=SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(router_response)
                    )
                )
            ]
        )
    )

    monkeypatch.setattr(
        intent_router,
        "generate_llm_response",
        mock_generate,
    )

    result = await intent_router.route_user_intent(
        user_message="Analyze my sprint progress.",
        project_id=1,
    )

    assert result["intent"] == "sprint_analysis"
    assert result["selected_agents"] == ["sprint"]

    mock_generate.assert_awaited_once()
