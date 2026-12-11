
import json
from typing import Any

from app.services.llm_service import generate_llm_response


AVAILABLE_AGENTS = {
    "sprint",
    "bug",
    "meeting",
    "planning",
    "integration",
}

INTENT_AGENT_MAPPING = {
    "sprint_analysis": {"sprint"},
    "bug_analysis": {"bug"},
    "meeting_analysis": {"meeting"},
    "planning": {"planning"},
    "general": set(),
    "clarification_needed": set(),
    "integration_analysis": {"integration"},
}


ROUTER_SYSTEM_PROMPT = """
You are the intent router for Enginuity-AI, an AI Engineering Project Manager.

Your task is to classify the user's latest request and select the relevant
specialist agents.

Available agents:
1. sprint: sprint progress, sprint performance, sprint metrics.
2. bug: bugs, defects, GitHub issues, issue analysis.
3. meeting: meeting notes, decisions, action items, blockers discussed
   in meetings, and meeting summaries.
4. planning: sprint planning, task prioritization, workload planning,
   and recommendations.
5. integration: GitHub repositories, commits, pull requests,
   Jira projects, boards, issues, and Google Calendar events.

Supported intents:
- sprint_analysis
- bug_analysis
- meeting_analysis
- planning
- multi_agent
- general
- clarification_needed
- integration_analysis

Routing rules:
- Select one specialist for a request that clearly belongs to one area.
- Select multiple specialists when the request genuinely requires them.
- Use general when the user asks a general question or has a conversation
  that does not require project-specific specialist analysis.
- Use clarification_needed when the request is too ambiguous to route.
- Do not select agents just because they might be useful.
- Use conversation history to understand follow-up references.
- Classify the latest user message, not an earlier message.
- Never invent agent names.

Return only a valid JSON object with exactly these fields:
{
    "intent": "supported_intent",
    "selected_agents": ["agent_name"],
    "clarification_required": false,
    "clarification_question": null
}

Additional output rules:
- For multi_agent, select at least two agents.
- For general, select no agents.
- For clarification_needed, select no agents, set
  clarification_required to true, and provide a concise question.
- For all other intents, set clarification_required to false and
  clarification_question to null.
"""


def validate_router_output(data: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize the intent router's JSON response."""

    required_fields = {
        "intent",
        "selected_agents",
        "clarification_required",
        "clarification_question",
    }

    if not isinstance(data, dict) or set(data.keys()) != required_fields:
        raise ValueError("Intent router returned an invalid response structure.")

    intent = data["intent"]
    selected_agents = data["selected_agents"]
    clarification_required = data["clarification_required"]
    clarification_question = data["clarification_question"]

    supported_intents = set(INTENT_AGENT_MAPPING) | {"multi_agent"}

    if intent not in supported_intents:
        raise ValueError("Intent router returned an unsupported intent.")

    if not isinstance(selected_agents, list):
        raise ValueError("selected_agents must be a list.")

    if not all(
        isinstance(agent, str) and agent in AVAILABLE_AGENTS
        for agent in selected_agents
    ):
        raise ValueError("Intent router selected an invalid agent.")

    if len(selected_agents) != len(set(selected_agents)):
        raise ValueError("Intent router returned duplicate agents.")

    if not isinstance(clarification_required, bool):
        raise ValueError("clarification_required must be a boolean.")

    if intent == "multi_agent":
        if len(selected_agents) < 2:
            raise ValueError("multi_agent requires at least two agents.")

    elif set(selected_agents) != INTENT_AGENT_MAPPING[intent]:
        raise ValueError("Selected agents do not match the declared intent.")

    if clarification_required:
        if intent != "clarification_needed" or selected_agents:
            raise ValueError("Invalid clarification routing response.")

        if not isinstance(clarification_question, str):
            raise ValueError("A clarification question is required.")

        if not clarification_question.strip():
            raise ValueError("The clarification question cannot be empty.")

    else:
        if intent == "clarification_needed":
            raise ValueError("clarification_needed requires clarification.")

        if clarification_question is not None:
            raise ValueError("Unexpected clarification question.")

    return {
        "intent": intent,
        "selected_agents": selected_agents,
        "clarification_required": clarification_required,
        "clarification_question": clarification_question,
    }


async def route_user_intent(
    user_message: str,
    conversation_history: list[dict[str, Any]] | None = None,
    project_id: int | None = None,
) -> dict[str, Any]:
    """Classify a user request and select the relevant specialist agents."""

    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("user_message cannot be empty.")

    messages = [
        {
            "role": "system",
            "content": ROUTER_SYSTEM_PROMPT,
        }
    ]

    # Include recent conversation context, excluding unsupported roles.
    history_messages = []

    for message in (conversation_history or [])[-8:]:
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

    # Avoid including the current user message twice if it is already
    # present in the persisted conversation history.
    if (
        history_messages
        and history_messages[-1]["role"] == "user"
        and history_messages[-1]["content"].strip() == user_message.strip()
    ):
        history_messages.pop()

    messages.extend(history_messages)

    project_context = (
        f"Project ID: {project_id}"
        if project_id is not None
        else "No project is associated with this conversation."
    )

    messages.append({
        "role": "user",
        "content": (
            f"{project_context}\n\n"
            f"Latest user request:\n{user_message}"
        ),
    })

    response = await generate_llm_response(
        messages=messages,
        response_format={"type": "json_object"},
    )

    response_content = response.choices[0].message.content

    if not response_content:
        raise ValueError("Groq returned an empty intent response.")

    try:
        router_data = json.loads(response_content)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Groq returned invalid JSON for intent routing."
        ) from exc

    return validate_router_output(router_data)
