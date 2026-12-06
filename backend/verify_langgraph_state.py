
from langgraph.graph import StateGraph, START, END

from app.agents.state import EnginuityState


# Simulate Sprint Agent
def sprint_agent(state: EnginuityState):
    return {
        "agent_results": {
            "sprint": "Sprint is 70% complete."
        }
    }


# Simulate Bug Agent
def bug_agent(state: EnginuityState):
    return {
        "agent_results": {
            "bugs": "5 unresolved bugs identified."
        }
    }


# Create the graph
builder = StateGraph(EnginuityState)

builder.add_node("sprint_agent", sprint_agent)
builder.add_node("bug_agent", bug_agent)

# Define execution order
builder.add_edge(START, "sprint_agent")
builder.add_edge("sprint_agent", "bug_agent")
builder.add_edge("bug_agent", END)

# Compile the graph
graph = builder.compile()

# Execute the graph
result = graph.invoke({})

# Verify reducer behaviour
expected_results = {
    "sprint": "Sprint is 70% complete.",
    "bugs": "5 unresolved bugs identified."
}

assert result["agent_results"] == expected_results

print("LangGraph reducer verification successful!")
print("Final agent results:")
print(result["agent_results"])
