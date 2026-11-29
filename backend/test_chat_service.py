
from app.services.chat_service import (
    build_system_prompt,
    build_llm_messages,
    get_conversation_history,
)


def test_build_system_prompt():

    prompt = build_system_prompt()

    assert isinstance(prompt, str)
    assert "Enginuity-AI" in prompt
    assert "AI Engineering Project Manager" in prompt


def test_build_llm_messages():

    history = [
        {
            "role": "user",
            "content": "Show my sprint progress",
        },
        {
            "role": "assistant",
            "content": "Your sprint is progressing well.",
        },
    ]

    messages = build_llm_messages(history)

    assert messages[0]["role"] == "system"
    assert messages[1] == history[0]
    assert messages[2] == history[1]
    assert len(messages) == 3


def test_get_conversation_history(db_session):

    history = get_conversation_history(
        db_session,
        conversation_id=1,
    )

    assert isinstance(history, list)
