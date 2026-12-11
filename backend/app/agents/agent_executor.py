
from sqlalchemy.orm import Session

from app.agents.agent_registry import create_agent_registry
from app.agents.state import EnginuityState


def create_agent_executor_node(db: Session):
    """Create a node that executes the next selected specialist agent."""

    agent_registry = create_agent_registry(db)

    async def agent_executor_node(state: EnginuityState) -> dict:
        selected_agents = state.get("selected_agents", [])
        executed_agents = state.get("executed_agents", [])

        agent_order = [
            "sprint",
            "bug",
            "meeting",
            "planning",
            "integration",
        ]

        agent_name = next(
            (
                agent
                for agent in agent_order
                if agent in selected_agents
                and agent not in executed_agents
            ),
            None,
        )

        if agent_name is None:
            return {}

        agent_node = agent_registry[agent_name]

        result = await agent_node(state)

        return {
            **result,
            "executed_agents": [agent_name],
        }

    return agent_executor_node
