
from app.services.chat_service import (
    build_system_prompt,
    build_llm_messages,
    get_conversation_history,
)

from app.models.conversation import Conversation
from app.models.chat_message import ChatMessage

from app.services.chat_service import persist_llm_messages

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


def test_persist_llm_messages(db_session):

    conversation = Conversation(
        title="Test Conversation",
        user_id=1,
    )

    db_session.add(conversation)
    db_session.commit()
    db_session.refresh(conversation)

    messages = [
        {
            "role": "system",
            "content": "You are Enginuity-AI.",
        },
        {
            "role": "user",
            "content": "Show my project details.",
        },
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_123",
                    "type": "function",
                    "function": {
                        "name": "get_project_details",
                        "arguments": '{"project_id": 5}',
                    },
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "call_123",
            "content": '{"project_id": 5}',
        },
        {
            "role": "assistant",
            "content": "Here are your project details.",
        },
    ]

    persist_llm_messages(
        db=db_session,
        conversation_id=conversation.id,
        messages=messages,
    )

    saved_messages = (
        db_session.query(ChatMessage)
        .filter(
            ChatMessage.conversation_id == conversation.id
        )
        .order_by(ChatMessage.id)
        .all()
    )

    assert len(saved_messages) == 3

    assert saved_messages[0].role == "assistant"
    assert saved_messages[0].tool_calls[0]["id"] == "call_123"

    assert saved_messages[1].role == "tool"
    assert saved_messages[1].tool_call_id == "call_123"

    assert saved_messages[2].role == "assistant"
    assert (
        saved_messages[2].content
        == "Here are your project details."
    )
