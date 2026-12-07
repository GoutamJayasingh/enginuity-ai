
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

        # Build temporary LangGraph workflow
        builder = StateGraph(EnginuityState)

        builder.add_node(
            "bug_agent",
            create_bug_agent_node(db),
        )

        builder.add_edge(START, "bug_agent")
        builder.add_edge("bug_agent", END)

        graph = builder.compile()

        # Test 1: Live Groq-powered execution
        initial_state = {
            "user_message": (
                "Analyze the bugs in this project. "
                "Explain the bug distribution and "
                "provide evidence-based recommendations."
            ),
            "project_id": project.id,
            "authenticated_user_id": project.owner_id,
        }

        result = await graph.ainvoke(initial_state)

        assert result["agent_status"]["bug"] == "completed"

        print("TEST 1 PASSED: Groq-powered Bug Agent execution")

        # Test 2: Verify structured data
        bug_result = result["agent_results"]["bug"]

        assert "data" in bug_result
        assert "analysis" in bug_result

        bug_data = bug_result["data"]
        analysis = bug_result["analysis"]

        assert bug_data["project_id"] == project.id
        assert isinstance(analysis, str)
        assert len(analysis) > 0

        print("TEST 2 PASSED: Structured bug data and AI analysis")

        # Test 3: Verify actual bug classification
        assert bug_data["total_bugs"] == 0
        assert bug_data["non_bug_issues"] == 1

        print("TEST 3 PASSED: Actual bug classification preserved")

        # Test 4: Unauthorized execution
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

        print("TEST 4 PASSED: Unauthorized execution rejected")

        print("\nALL BUG AGENT INTELLIGENCE TESTS PASSED")

        print("\nPROJECT BUG DATA:")
        print(bug_data)

        print("\nGROQ BUG ANALYSIS:")
        print(analysis)

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
