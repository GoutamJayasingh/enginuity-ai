
from app.agents.intent_router import route_user_intent
from app.agents.state import EnginuityState


async def intent_router_node(state: EnginuityState) -> dict:
    """Classify the user request and update LangGraph state."""

    routing_result = await route_user_intent(
        user_message=state.get("user_message", ""),
        conversation_history=state.get("conversation_history", []),
        project_id=state.get("project_id"),
    )

    return {
        "intent": routing_result["intent"],
        "selected_agents": routing_result["selected_agents"],
        "clarification_required": routing_result[
            "clarification_required"
        ],
        "clarification_question": routing_result[
            "clarification_question"
        ],
    }
