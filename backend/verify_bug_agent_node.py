
import asyncio
import app.db.base_imports

from app.db.session import SessionLocal
from app.models.project import Project
from app.agents.state import EnginuityState
from app.agents.bug_agent import create_bug_agent_node
from langgraph.graph import StateGraph, START, END


async def main():
    db = SessionLocal()

    try:
        project = (
            db.query(Project)
            .filter(Project.id == 1)
            .first()
        )

        assert project is not None, "Test project not found."

        # Build a temporary LangGraph workflow
        builder = StateGraph(EnginuityState)

        builder.add_node(
            "bug_agent",
            create_bug_agent_node(db),
        )

        builder.add_edge(START, "bug_agent")
        builder.add_edge("bug_agent", END)

        graph = builder.compile()

        # Test 1: Authorized execution
        initial_state = {
            "user_message": "Analyze project bugs",
            "project_id": project.id,
            "authenticated_user_id": project.owner_id,
        }

        result = await graph.ainvoke(initial_state)

        assert result["agent_status"]["bug"] == "completed"
        print("TEST 1 PASSED: Authorized LangGraph execution")

        # Test 2: Agent results stored in shared state
        bug_data = result["agent_results"]["bug"]

        assert bug_data["project_id"] == project.id
        assert "total_bugs" in bug_data
        assert "bugs" in bug_data

        print("TEST 2 PASSED: Bug analysis stored in shared state")

        # Test 3: Unauthorized execution
        unauthorized_state = {
            "user_message": "Analyze project bugs",
            "project_id": project.id,
            "authenticated_user_id": -1,
        }

        unauthorized_result = await graph.ainvoke(
            unauthorized_state
        )

        assert (
            unauthorized_result["agent_status"]["bug"]
            == "failed"
        )

        assert (
            "bug" in unauthorized_result["agent_errors"]
        )

        print("TEST 3 PASSED: Unauthorized execution rejected")

        # Test 4: Missing project context
        missing_project_state = {
            "user_message": "Analyze project bugs",
            "authenticated_user_id": project.owner_id,
        }

        missing_project_result = await graph.ainvoke(
            missing_project_state
        )

        assert (
            missing_project_result["agent_status"]["bug"]
            == "failed"
        )

        print("TEST 4 PASSED: Missing project context handled")

        print("\nALL BUG AGENT NODE TESTS PASSED")

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
