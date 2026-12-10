
from sqlalchemy.orm import Session
from langgraph.graph import END, START, StateGraph

from app.agents.graph_routing import route_to_specialist_agents
from app.agents.agent_executor import create_agent_executor_node
from app.agents.router_node import intent_router_node
from app.agents.state import EnginuityState


def create_agent_graph(db: Session):
    """Build and compile the sequential specialist-agent workflow."""

    builder = StateGraph(EnginuityState)

    # Register graph nodes.
    builder.add_node("intent_router", intent_router_node)
    builder.add_node(
        "agent_executor",
        create_agent_executor_node(db),
    )

    # Start with intent classification.
    builder.add_edge(START, "intent_router")

    # Route to the executor or skip specialist execution.
    routing_map = {
        "sprint": "agent_executor",
        "bug": "agent_executor",
        "meeting": "agent_executor",
        "planning": "agent_executor",
        "skip_agents": END,
    }

    builder.add_conditional_edges(
        "intent_router",
        route_to_specialist_agents,
        routing_map,
    )

    # Continue sequential execution until all selected agents finish.
    builder.add_conditional_edges(
        "agent_executor",
        route_to_specialist_agents,
        routing_map,
    )

    return builder.compile()
