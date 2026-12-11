
from app.agents.state import EnginuityState

from app.services.mcp_connection_service import (
    get_mcp_server_parameters,
)

from app.services.mcp_client_service import (
    connect_to_mcp_server,
    discover_mcp_tools,
)

from app.services.mcp_tool_adapter import (
    convert_mcp_tools_to_groq_format,
)

from app.services.tool_call_orchestrator import (
    run_tool_call_loop,
)


INTEGRATION_AGENT_SYSTEM_PROMPT = """
You are the Integration Agent for Enginuity-AI,
an AI Engineering Project Management assistant.

Your responsibility is to handle external integration requests
using the available MCP tools.

Supported integrations include:

1. GitHub:
   - Repository information.
   - Commits and repository activity.
   - Pull requests and analytics.

2. Jira:
   - Projects and boards.
   - Sprints and issues.
   - Project information.

3. Google Calendar:
   - Calendar events and scheduling information.
   - Event availability and details.

Guidelines:

1. Use MCP tools when external integration data is required.
2. Select tools relevant to the user's request.
3. Never invent tool results or external information.
4. Never claim an operation succeeded unless a tool confirms it.
5. Never expose passwords, API keys, or access tokens.
6. Never attempt to bypass backend security policies.
7. Calendar modifications require explicit user confirmation.
8. If an operation is blocked, explain the restriction clearly.
9. Do not perform unrelated internal project analysis.
10. Provide a clear and concise response.
"""


async def integration_agent_node(
    state: EnginuityState,
) -> dict:
    """Execute external integration requests through secure MCP tools."""

    authenticated_user_id = state.get("authenticated_user_id")

    if not isinstance(authenticated_user_id, int):
        return {
            "agent_status": {
                "integration": "failed",
            },
            "agent_errors": {
                "integration": "Authenticated user context is unavailable.",
            },
        }

    user_message = state.get("user_message", "")
    conversation_history = state.get("conversation_history", [])
    project_id = state.get("project_id")

    messages = [
        {
            "role": "system",
            "content": INTEGRATION_AGENT_SYSTEM_PROMPT,
        }
    ]

    # Include recent conversation history.
    history_messages = []

    for message in conversation_history[-8:]:
        role = message.get("role")
        content = message.get("content")

        if role not in {"user", "assistant"}:
            continue

        if not isinstance(content, str) or not content.strip():
            continue

        history_messages.append({
            "role": role,
            "content": content,
        })

    # Avoid duplicating the current user message.
    if (
        history_messages
        and history_messages[-1]["role"] == "user"
        and history_messages[-1]["content"].strip()
        == user_message.strip()
    ):
        history_messages.pop()

    messages.extend(history_messages)

    project_context = (
        f"Associated project ID: {project_id}"
        if project_id is not None
        else "No project is associated with this conversation."
    )

    messages.append({
        "role": "user",
        "content": (
            f"{project_context}\n\n"
            f"User request:\n{user_message}"
        ),
    })

    try:
        # Establish an MCP connection.
        async with connect_to_mcp_server(
            get_mcp_server_parameters()
        ) as session:

            # Discover available MCP tools.
            mcp_tools = await discover_mcp_tools(session)

            # Convert MCP schemas into Groq-compatible schemas.
            groq_tools = convert_mcp_tools_to_groq_format(
                mcp_tools
            )

            # Execute tool calls through the existing secure loop.
            assistant_response, _ = await run_tool_call_loop(
                messages=messages,
                tools=groq_tools,
                session=session,
                authenticated_user_id=authenticated_user_id,
            )

        final_response = assistant_response.content

        if not isinstance(final_response, str) or not final_response.strip():
            raise ValueError(
                "The Integration Agent received an empty response."
            )

        return {
            "agent_results": {
                "integration": {
                    "analysis": final_response.strip(),
                },
            },
            "agent_status": {
                "integration": "completed",
            },
        }

    except PermissionError:
        return {
            "agent_results": {
                "integration": {
                    "analysis": (
                        "This calendar modification requires explicit "
                        "user confirmation. The operation was not executed."
                    ),
                },
            },
            "agent_status": {
                "integration": "blocked",
            },
        }

    except Exception as exc:
        return {
            "agent_status": {
                "integration": "failed",
            },
            "agent_errors": {
                "integration": str(exc),
            },
        }


def create_integration_agent_node():
    """Return the Integration Agent node."""

    return integration_agent_node
