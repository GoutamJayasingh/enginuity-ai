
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

    mock_graph = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value={
                "final_response": "Your project is active."
            }
        )
    )

    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: mock_graph,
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
    assert response_data["content"] == "Your project is active."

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

    # Verify authenticated context reaches LangGraph.
    mock_graph.ainvoke.assert_awaited_once()

    graph_state = mock_graph.ainvoke.await_args.args[0]

    assert graph_state["authenticated_user_id"] is not None
    assert graph_state["user_message"] == "Give me my project status."
    assert graph_state["conversation_history"] == []


def test_continue_existing_conversation(
    client,
    db_session,
    monkeypatch,
):
    mock_graph = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value={
                "final_response": "Here is your updated project status."
            }
        )
    )

    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: mock_graph,
    )

    first_response = client.post(
        "/chat",
        json={"message": "Give me my project status."},
    )

    assert first_response.status_code == 200

    conversation_id = first_response.json()["conversation_id"]

    second_response = client.post(
        "/chat",
        json={
            "message": "What should I work on next?",
            "conversation_id": conversation_id,
        },
    )

    assert second_response.status_code == 200
    assert (
        second_response.json()["content"]
        == "Here is your updated project status."
    )

    assert mock_graph.ainvoke.await_count == 2

    second_graph_state = (
        mock_graph.ainvoke.await_args_list[1].args[0]
    )

    history = second_graph_state["conversation_history"]

    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[0]["content"] == "Give me my project status."
    assert history[1]["role"] == "assistant"

    assert second_graph_state["user_message"] == (
        "What should I work on next?"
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
        full_name="Another User",
        email="another_user@example.com",
        password_hash="test_password",
    )
    db_session.add(other_user)
    db_session.commit()
    db_session.refresh(other_user)

    # Create a conversation owned by the other user.
    other_conversation = Conversation(
        user_id=other_user.id,
    )
    db_session.add(other_conversation)
    db_session.commit()
    db_session.refresh(other_conversation)

    # Ensure LangGraph is never executed.
    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: pytest.fail(
            "LangGraph must not execute for an unauthorized conversation."
        ),
    )

    response = client.post(
        "/chat",
        json={
            "message": "Show me the project status.",
            "conversation_id": other_conversation.id,
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found."


def test_cannot_create_conversation_for_another_users_project(
    client,
    db_session,
    monkeypatch,
):
    from app.models.project import Project
    from app.models.user import User

    other_user = User(
        full_name="Another User",
        email="project_owner@example.com",
        password_hash="test_password",
    )
    db_session.add(other_user)
    db_session.commit()
    db_session.refresh(other_user)

    other_project = Project(
        name="Another User Project",
        owner_id=other_user.id,
    )
    db_session.add(other_project)
    db_session.commit()
    db_session.refresh(other_project)

    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: pytest.fail(
            "LangGraph must not execute for an unauthorized project."
        ),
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
    monkeypatch,
):
    mock_graph = SimpleNamespace(
        ainvoke=AsyncMock(
            side_effect=RuntimeError(
                "LangGraph execution failed."
            )
        )
    )

    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: mock_graph,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Analyze my project."
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Unable to process the chat request."
    )

    mock_graph.ainvoke.assert_awaited_once()


def test_chat_blocks_unconfirmed_calendar_mutation(
    client,
    monkeypatch,
):
    blocked_response = (
        "This calendar modification requires explicit "
        "user confirmation. The operation was not executed."
    )

    mock_graph = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value={
                "final_response": blocked_response
            }
        )
    )

    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: mock_graph,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Delete my calendar event."
        },
    )

    assert response.status_code == 200
    assert response.json()["content"] == blocked_response

    mock_graph.ainvoke.assert_awaited_once()

def test_chat_retrieves_project_context(
    client,
    db_session,
    test_user,
    monkeypatch,
):
    from app.models.project import Project

    # Create a project owned by the authenticated test user.
    project = Project(
        name="Test Project",
        description="Project for Chat API testing.",
        owner_id=test_user.id,
    )

    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)

    mock_graph = SimpleNamespace(
        ainvoke=AsyncMock(
            return_value={
                "final_response": (
                    "Project context analyzed successfully."
                )
            }
        )
    )

    monkeypatch.setattr(
        chat_api,
        "create_agent_graph",
        lambda db: mock_graph,
    )

    response = client.post(
        "/chat",
        json={
            "message": "Summarize my project meeting notes.",
            "project_id": project.id,
        },
    )

    assert response.status_code == 200
    assert (
        response.json()["content"]
        == "Project context analyzed successfully."
    )

    mock_graph.ainvoke.assert_awaited_once()

    graph_state = mock_graph.ainvoke.await_args.args[0]

    assert graph_state["project_id"] == project.id
    assert graph_state["authenticated_user_id"] == test_user.id
    assert graph_state["user_message"] == (
        "Summarize my project meeting notes."
    )