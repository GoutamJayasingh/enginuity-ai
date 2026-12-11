
from sqlalchemy.orm import Session
from langgraph.graph import END, START, StateGraph

from app.agents.graph_routing import route_to_specialist_agents
from app.agents.agent_executor import create_agent_executor_node
from app.agents.router_node import intent_router_node
from app.agents.response_synthesizer import (
    response_synthesizer_node,
)
from app.agents.state import EnginuityState


def create_agent_graph(db: Session):
    """Build and compile the sequential multi-agent workflow."""

    builder = StateGraph(EnginuityState)

    # Register graph nodes.
    builder.add_node("intent_router", intent_router_node)
    builder.add_node(
        "agent_executor",
        create_agent_executor_node(db),
    )
    builder.add_node(
        "response_synthesizer",
        response_synthesizer_node,
    )

    # Start with intent classification.
    builder.add_edge(START, "intent_router")

    # Route to specialists or directly to synthesis.
    routing_map = {
        "sprint": "agent_executor",
        "bug": "agent_executor",
        "meeting": "agent_executor",
        "planning": "agent_executor",
        "integration": "agent_executor",
        "skip_agents": "response_synthesizer",
    }

    builder.add_conditional_edges(
        "intent_router",
        route_to_specialist_agents,
        routing_map,
    )

    # Continue sequential execution until all selected
    # specialist agents have completed.
    builder.add_conditional_edges(
        "agent_executor",
        route_to_specialist_agents,
        routing_map,
    )

    # Generate the final response.
    builder.add_edge(
        "response_synthesizer",
        END,
    )

    return builder.compile()
