
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.agents import response_synthesizer


def mock_groq_response(content):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content)
            )
        ]
    )


@pytest.mark.asyncio
async def test_synthesizer_generates_final_response(monkeypatch):
    mock_generate = AsyncMock(
        return_value=mock_groq_response(
            "Your sprint analysis is complete."
        )
    )

    monkeypatch.setattr(
        response_synthesizer,
        "generate_llm_response",
        mock_generate,
    )

    result = await response_synthesizer.response_synthesizer_node({
        "user_message": "Analyze my sprint.",
        "intent": "sprint_analysis",
        "agent_results": {
            "sprint": {"analysis": "One issue remains open."}
        },
        "agent_status": {"sprint": "success"},
        "agent_errors": {},
        "conversation_history": [],
    })

    assert result["final_response"] == (
        "Your sprint analysis is complete."
    )

    mock_generate.assert_awaited_once()


@pytest.mark.asyncio
async def test_synthesizer_includes_specialist_results(monkeypatch):
    mock_generate = AsyncMock(
        return_value=mock_groq_response("Analysis complete.")
    )

    monkeypatch.setattr(
        response_synthesizer,
        "generate_llm_response",
        mock_generate,
    )

    await response_synthesizer.response_synthesizer_node({
        "user_message": "Analyze sprint progress.",
        "intent": "sprint_analysis",
        "agent_results": {
            "sprint": {"analysis": "Two open issues."}
        },
        "agent_status": {"sprint": "success"},
        "agent_errors": {},
        "conversation_history": [],
    })

    messages = mock_generate.await_args.args[0]

    assert "Two open issues." in messages[-1]["content"]
    assert "sprint_analysis" in messages[-1]["content"]


@pytest.mark.asyncio
async def test_synthesizer_includes_only_last_eight_history_messages(
    monkeypatch,
):
    mock_generate = AsyncMock(
        return_value=mock_groq_response("Response generated.")
    )

    monkeypatch.setattr(
        response_synthesizer,
        "generate_llm_response",
        mock_generate,
    )

    history = [
        {
            "role": "user",
            "content": f"Message {index}",
        }
        for index in range(10)
    ]

    await response_synthesizer.response_synthesizer_node({
        "user_message": "Continue.",
        "conversation_history": history,
    })

    messages = mock_generate.await_args.args[0]
    history_messages = messages[1:-1]

    assert len(history_messages) == 8
    assert history_messages[0]["content"] == "Message 2"
    assert history_messages[-1]["content"] == "Message 9"


@pytest.mark.asyncio
async def test_synthesizer_does_not_expose_raw_agent_errors(monkeypatch):
    mock_generate = AsyncMock(
        return_value=mock_groq_response(
            "Sprint analysis completed, but Bug analysis was unavailable."
        )
    )

    monkeypatch.setattr(
        response_synthesizer,
        "generate_llm_response",
        mock_generate,
    )

    await response_synthesizer.response_synthesizer_node({
        "user_message": "Analyze my project.",
        "intent": "multi_agent",
        "agent_results": {
            "sprint": {"analysis": "Sprint analysis completed."}
        },
        "agent_status": {
            "sprint": "success",
            "bug": "failed",
        },
        "agent_errors": {
            "bug": "Internal database connection failure."
        },
        "conversation_history": [],
    })

    messages = mock_generate.await_args.args[0]
    synthesis_prompt = messages[-1]["content"]

    assert "bug" in synthesis_prompt
    assert "failed_agents" in synthesis_prompt
    assert "Internal database connection failure." not in (
        synthesis_prompt
    )


@pytest.mark.asyncio
async def test_clarification_bypasses_groq(monkeypatch):
    mock_generate = AsyncMock()

    monkeypatch.setattr(
        response_synthesizer,
        "generate_llm_response",
        mock_generate,
    )

    result = await response_synthesizer.response_synthesizer_node({
        "user_message": "Analyze it.",
        "clarification_required": True,
        "clarification_question": "Which project do you mean?",
    })

    assert result["final_response"] == (
        "Which project do you mean?"
    )

    mock_generate.assert_not_awaited()


@pytest.mark.asyncio
async def test_empty_groq_response_raises_value_error(monkeypatch):
    mock_generate = AsyncMock(
        return_value=mock_groq_response("")
    )

    monkeypatch.setattr(
        response_synthesizer,
        "generate_llm_response",
        mock_generate,
    )

    with pytest.raises(
        ValueError,
        match="empty response",
    ):
        await response_synthesizer.response_synthesizer_node({
            "user_message": "Analyze my sprint.",
            "conversation_history": [],
        })
