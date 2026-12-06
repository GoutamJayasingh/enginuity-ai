
import asyncio

from app.agents.intent_router import (
    route_user_intent,
    validate_router_output,
)


TEST_CASES = [
    {
        "name": "Sprint analysis",
        "message": "How is our current sprint progressing?",
        "expected_intent": "sprint_analysis",
        "expected_agents": ["sprint"],
    },
    {
        "name": "Bug analysis",
        "message": "Analyze the bugs and defects in our project.",
        "expected_intent": "bug_analysis",
        "expected_agents": ["bug"],
    },
    {
        "name": "Meeting analysis",
        "message": "Summarize the decisions and action items from our meetings.",
        "expected_intent": "meeting_analysis",
        "expected_agents": ["meeting"],
    },
    {
        "name": "Planning",
        "message": "Help me prioritize tasks for our next sprint.",
        "expected_intent": "planning",
        "expected_agents": ["planning"],
    },
    {
        "name": "Multi-agent analysis",
        "message": (
            "Analyze our sprint progress and identify the major bugs "
            "affecting its completion."
        ),
        "expected_intent": "multi_agent",
        "expected_agents": ["sprint", "bug"],
    },
    {
        "name": "General question",
        "message": "What is LangGraph and why is it useful?",
        "expected_intent": "general",
        "expected_agents": [],
    },
]


async def test_live_routing():
    print("\n========== LIVE GROQ ROUTER TESTS ==========\n")

    for test in TEST_CASES:
        print(f"Test: {test['name']}")

        result = await route_user_intent(
            user_message=test["message"],
            conversation_history=[],
            project_id=1,
        )

        print("Router output:", result)

        assert result["intent"] == test["expected_intent"], (
            f"Expected intent '{test['expected_intent']}', "
            f"received '{result['intent']}'"
        )

        assert set(result["selected_agents"]) == set(
            test["expected_agents"]
        ), (
            f"Expected agents {test['expected_agents']}, "
            f"received {result['selected_agents']}"
        )

        print("Result: PASSED\n")


def test_output_validation():
    print("\n========== ROUTER VALIDATION TESTS ==========\n")

    # Test 1: Reject an unregistered agent.
    invalid_agent_response = {
        "intent": "bug_analysis",
        "selected_agents": ["unknown_agent"],
        "clarification_required": False,
        "clarification_question": None,
    }

    try:
        validate_router_output(invalid_agent_response)
    except ValueError:
        print("Invalid agent rejection: PASSED")
    else:
        raise AssertionError("Invalid agent was not rejected.")

    # Test 2: Reject multi-agent intent with only one agent.
    invalid_multi_agent_response = {
        "intent": "multi_agent",
        "selected_agents": ["sprint"],
        "clarification_required": False,
        "clarification_question": None,
    }

    try:
        validate_router_output(invalid_multi_agent_response)
    except ValueError:
        print("Invalid multi-agent selection rejection: PASSED")
    else:
        raise AssertionError(
            "Invalid multi-agent selection was not rejected."
        )

    # Test 3: Reject duplicate agent selections.
    duplicate_agent_response = {
        "intent": "multi_agent",
        "selected_agents": ["sprint", "sprint"],
        "clarification_required": False,
        "clarification_question": None,
    }

    try:
        validate_router_output(duplicate_agent_response)
    except ValueError:
        print("Duplicate agent rejection: PASSED")
    else:
        raise AssertionError("Duplicate agents were not rejected.")

    # Test 4: Accept a valid clarification response.
    clarification_response = {
        "intent": "clarification_needed",
        "selected_agents": [],
        "clarification_required": True,
        "clarification_question": "Which issue would you like analyzed?",
    }

    validated = validate_router_output(clarification_response)

    assert validated["clarification_required"] is True
    print("Valid clarification response: PASSED")

    print("\nAll validation tests passed.")


async def main():
    await test_live_routing()
    test_output_validation()

    print("\n========== ALL TESTS PASSED ==========")


if __name__ == "__main__":
    asyncio.run(main())
