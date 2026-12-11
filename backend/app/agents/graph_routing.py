
from app.agents.state import EnginuityState


AGENT_EXECUTION_ORDER = [
    "sprint",
    "bug",
    "meeting",
    "planning",
    "integration",
]


def route_to_specialist_agents(
    state: EnginuityState,
) -> str:
    """Select the next selected agent that has not executed."""

    selected_agents = state.get("selected_agents", [])
    executed_agents = state.get("executed_agents", [])

    for agent in AGENT_EXECUTION_ORDER:
        if (
            agent in selected_agents
            and agent not in executed_agents
        ):
            return agent

    return "skip_agents"
