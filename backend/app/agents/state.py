
import operator
from typing import Annotated, Any, TypedDict


class EnginuityState(TypedDict, total=False):

    # User input and conversation
    user_message: str
    conversation_history: list[dict[str, Any]]

    # Authentication and project context
    authenticated_user_id: int
    project_id: int | None

    # Intent routing
    intent: str
    selected_agents: list[str]
    clarification_required: bool
    clarification_question: str | None

    # RAG context
    retrieved_context: list[dict[str, Any]]

    # Specialist agent outputs
    agent_results: Annotated[
        dict[str, Any],
        operator.or_
    ]

    # Agent execution tracking
    agent_status: Annotated[
        dict[str, str],
        operator.or_
    ]
    executed_agents: Annotated[
        list[str],
        operator.add
    ]

    # Individual agent errors
    agent_errors: Annotated[
        dict[str, str],
        operator.or_
    ]

    # Final response and overall error
    final_response: str
    error: str | None
