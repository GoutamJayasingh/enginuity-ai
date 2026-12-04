
import pytest

from fastapi.testclient import TestClient

from main import app

from app.db.dependencies import get_db
from app.dependencies.current_user import get_current_user

from app.models.user import User

from contextlib import asynccontextmanager
from types import SimpleNamespace

from app.api import chat as chat_api

from unittest.mock import AsyncMock

@pytest.fixture
def test_user(db_session):

    user = User(
        full_name="Test Developer",
        email="test@example.com",
        password_hash="test_password_hash",
        role="developer",
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def client(db_session, test_user):

    def override_get_db():
        yield db_session

    def override_get_current_user():
        return test_user

    app.dependency_overrides[get_db] = override_get_db

    app.dependency_overrides[
        get_current_user
    ] = override_get_current_user

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def test_successful_chat_request(client, db_session, monkeypatch):

    @asynccontextmanager
    async def mock_mcp_connection(server_params):
        yield SimpleNamespace()

    async def mock_discover_tools(session):
        return []

    async def mock_run_tool_call_loop(
        messages,
        tools,
        session,
        authenticated_user_id,
    ):
        assistant_message = SimpleNamespace(
            content="Your project is active."
        )

        updated_messages = messages + [
            {
                "role": "assistant",
                "content": "Your project is active.",
            }
        ]

        return assistant_message, updated_messages

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    monkeypatch.setattr(
        chat_api,
        "discover_mcp_tools",
        mock_discover_tools,
    )

    monkeypatch.setattr(
        chat_api,
        "run_tool_call_loop",
        mock_run_tool_call_loop,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Give me my project status."
        },
    )

    assert response.status_code == 200

    response_data = response.json()

    assert response_data["conversation_id"] is not None
    assert response_data["message_id"] is not None
    assert response_data["role"] == "assistant"
    assert response_data["content"] == (
        "Your project is active."
    )

    # Verify both user and assistant messages were persisted.
    from app.models.chat_message import ChatMessage

    saved_messages = (
        db_session.query(ChatMessage)
        .filter(
            ChatMessage.conversation_id
            == response_data["conversation_id"]
        )
        .order_by(ChatMessage.id)
        .all()
    )

    assert len(saved_messages) == 2
    assert saved_messages[0].role == "user"
    assert saved_messages[1].role == "assistant"



def test_continue_existing_conversation(
    client,
    db_session,
    monkeypatch,
):

    @asynccontextmanager
    async def mock_mcp_connection(server_params):
        yield SimpleNamespace()

    async def mock_discover_tools(session):
        return []

    async def mock_run_tool_call_loop(
        messages,
        tools,
        session,
        authenticated_user_id,
    ):
        assistant_message = SimpleNamespace(
            content="Your sprint is progressing well."
        )

        updated_messages = messages + [
            {
                "role": "assistant",
                "content": "Your sprint is progressing well.",
            }
        ]

        return assistant_message, updated_messages

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    monkeypatch.setattr(
        chat_api,
        "discover_mcp_tools",
        mock_discover_tools,
    )

    monkeypatch.setattr(
        chat_api,
        "run_tool_call_loop",
        mock_run_tool_call_loop,
    )

    # First request: create a conversation.
    first_response = client.post(
        "/chat",
        json={
            "message": "Show my project status."
        },
    )

    assert first_response.status_code == 200

    conversation_id = first_response.json()["conversation_id"]

    # Second request: continue the same conversation.
    second_response = client.post(
        "/chat",
        json={
            "message": "How is my sprint progressing?",
            "conversation_id": conversation_id,
        },
    )

    assert second_response.status_code == 200

    second_data = second_response.json()

    assert second_data["conversation_id"] == conversation_id

    assert second_data["content"] == (
        "Your sprint is progressing well."
    )

    # Verify that both interactions were persisted.
    from app.models.chat_message import ChatMessage

    saved_messages = (
        db_session.query(ChatMessage)
        .filter(
            ChatMessage.conversation_id == conversation_id
        )
        .order_by(ChatMessage.id)
        .all()
    )

    assert len(saved_messages) == 4

    assert [message.role for message in saved_messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]

    assert saved_messages[2].content == (
        "How is my sprint progressing?"
    )


def test_cannot_access_another_users_conversation(
    client,
    db_session,
    monkeypatch,
):

    from app.models.conversation import Conversation
    from app.models.user import User

    # Create another user.
    other_user = User(
        full_name="Another Developer",
        email="another@example.com",
        password_hash="test_password_hash",
        role="developer",
    )

    db_session.add(other_user)
    db_session.commit()
    db_session.refresh(other_user)

    # Create a conversation owned by that user.
    other_conversation = Conversation(
        title="Private Conversation",
        user_id=other_user.id,
    )

    db_session.add(other_conversation)
    db_session.commit()
    db_session.refresh(other_conversation)

    # MCP and Groq must never be reached.
    mock_mcp_connection = AsyncMock()

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Show me this conversation.",
            "conversation_id": other_conversation.id,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."

    mock_mcp_connection.assert_not_called()


def test_cannot_create_conversation_for_another_users_project(
    client,
    db_session,
    monkeypatch,
):

    from app.models.user import User
    from app.models.project import Project

    # Create another user.
    other_user = User(
        full_name="Another Developer",
        email="project_owner@example.com",
        password_hash="test_password_hash",
        role="developer",
    )

    db_session.add(other_user)
    db_session.commit()
    db_session.refresh(other_user)

    # Create a project owned by the other user.
    other_project = Project(
        name="Private Project",
        description="Another user's project",
        owner_id=other_user.id,
    )

    db_session.add(other_project)
    db_session.commit()
    db_session.refresh(other_project)

    # MCP must never be reached.
    mock_mcp_connection = AsyncMock()

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Analyze this project.",
            "project_id": other_project.id,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Project not found."

    mock_mcp_connection.assert_not_called()


def test_reject_empty_chat_message(client):

    response = client.post(
        "/chat",
        json={
            "message": "",
        },
    )

    assert response.status_code == 422


def test_reject_chat_message_exceeding_max_length(client):

    response = client.post(
        "/chat",
        json={
            "message": "A" * 10001,
        },
    )

    assert response.status_code == 422


def test_chat_handles_orchestration_failure(
    client,
    db_session,
    monkeypatch,
):

    @asynccontextmanager
    async def mock_mcp_connection(server_params):
        yield SimpleNamespace()

    async def mock_discover_tools(session):
        return []

    async def mock_run_tool_call_loop(
        messages,
        tools,
        session,
        authenticated_user_id,
    ):
        raise RuntimeError(
            "Internal Groq connection failure"
        )

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    monkeypatch.setattr(
        chat_api,
        "discover_mcp_tools",
        mock_discover_tools,
    )

    monkeypatch.setattr(
        chat_api,
        "run_tool_call_loop",
        mock_run_tool_call_loop,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Analyze my project."
        },
    )

    assert response.status_code == 502

    assert response.json() == {
        "detail": "Unable to process the chat request."
    }

    assert "Internal Groq connection failure" not in (
        response.text
    )



def test_chat_blocks_unconfirmed_calendar_mutation(
    client,
    monkeypatch,
):

    @asynccontextmanager
    async def mock_mcp_connection(server_params):
        yield SimpleNamespace()

    async def mock_discover_tools(session):
        return []

    async def mock_run_tool_call_loop(
        messages,
        tools,
        session,
        authenticated_user_id,
    ):
        raise PermissionError(
            "Explicit user confirmation is required."
        )

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    monkeypatch.setattr(
        chat_api,
        "discover_mcp_tools",
        mock_discover_tools,
    )

    monkeypatch.setattr(
        chat_api,
        "run_tool_call_loop",
        mock_run_tool_call_loop,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Create a calendar event tomorrow."
        },
    )

    assert response.status_code == 403

    assert response.json() == {
        "detail": (
            "Explicit confirmation is required "
            "for this operation."
        )
    }


def test_chat_retrieves_project_context(
    client,
    db_session,
    test_user,
    monkeypatch,
):
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    from app.models.project import Project

    # Create a project owned by the authenticated user.
    project = Project(
        name="RAG Test Project",
        description="Testing RAG integration",
        owner_id=test_user.id,
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    # Mock MCP connection.
    @asynccontextmanager
    async def mock_mcp_connection(server_params):
        yield SimpleNamespace()

    async def mock_discover_tools(session):
        return []

    # Track retrieval arguments.
    retrieval_calls = []

    def mock_retrieve_context(
        query,
        project_id,
        owner_id,
        db,
        n_results=5,
    ):
        retrieval_calls.append({
            "query": query,
            "project_id": project_id,
            "owner_id": owner_id,
            "n_results": n_results,
        })

        return [
            {
                "document": (
                    "Authentication endpoint failure "
                    "is blocking integration testing."
                ),
                "metadata": {
                    "title": "Sprint Planning Meeting",
                    "meeting_note_id": 1,
                },
                "distance": 0.35,
            }
        ]

    async def mock_run_tool_call_loop(
        messages,
        tools,
        session,
        authenticated_user_id,
    ):
        # Verify retrieved context reached the LLM.
        assert (
            "Authentication endpoint failure"
            in messages[0]["content"]
        )

        assert authenticated_user_id == test_user.id

        assistant_message = SimpleNamespace(
            content="Authentication is blocking integration testing."
        )

        updated_messages = messages + [
            {
                "role": "assistant",
                "content": assistant_message.content,
            }
        ]

        return assistant_message, updated_messages

    monkeypatch.setattr(
        chat_api,
        "connect_to_mcp_server",
        mock_mcp_connection,
    )

    monkeypatch.setattr(
        chat_api,
        "discover_mcp_tools",
        mock_discover_tools,
    )

    monkeypatch.setattr(
        chat_api,
        "retrieve_relevant_meeting_notes",
        mock_retrieve_context,
    )

    monkeypatch.setattr(
        chat_api,
        "run_tool_call_loop",
        mock_run_tool_call_loop,
    )

    # Send a project-specific chat request.
    response = client.post(
        "/chat",
        json={
            "message": "What is blocking integration testing?",
            "project_id": project.id,
        },
    )

    # Verify the API response.
    assert response.status_code == 200

    assert response.json()["content"] == (
        "Authentication is blocking integration testing."
    )

    # Verify retrieval used the correct identity and project.
    assert len(retrieval_calls) == 1

    assert retrieval_calls[0] == {
        "query": "What is blocking integration testing?",
        "project_id": project.id,
        "owner_id": test_user.id,
        "n_results": 5,
    }
