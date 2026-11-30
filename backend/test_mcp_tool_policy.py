
from app.services.mcp_tool_policy import (
    requires_owner_id,
    requires_confirmation,
)

from app.services.mcp_tool_policy import (
    prepare_tool_arguments,
)

import pytest

from app.services.mcp_tool_policy import (
    validate_tool_confirmation,
)

def test_owner_scoped_tools():

    assert requires_owner_id("get_project_details")
    assert requires_owner_id("get_all_projects")
    assert requires_owner_id("get_project_sprints")
    assert requires_owner_id("get_github_commits")

    assert not requires_owner_id("get_jira_projects_mcp")
    assert not requires_owner_id("get_upcoming_calendar_events")


def test_confirmation_required_tools():

    assert requires_confirmation("create_google_calendar_event")
    assert requires_confirmation("update_google_calendar_event")
    assert requires_confirmation("delete_google_calendar_event")

    assert not requires_confirmation("get_project_details")
    assert not requires_confirmation("get_github_analytics")


def test_unknown_tools():

    assert not requires_owner_id("unknown_tool")
    assert not requires_confirmation("unknown_tool")


print("MCP Tool Security Policy tests configured.")


def test_authenticated_owner_id_injection():

    arguments = {
        "project_id": 5,
        "owner_id": 999,
    }

    prepared = prepare_tool_arguments(
        tool_name="get_project_details",
        arguments=arguments,
        authenticated_user_id=12,
    )

    assert prepared["project_id"] == 5
    assert prepared["owner_id"] == 12


def test_non_owner_scoped_arguments_unchanged():

    arguments = {
        "project_key": "SCRUM",
        "max_results": 20,
    }

    prepared = prepare_tool_arguments(
        tool_name="get_jira_issues_mcp",
        arguments=arguments,
        authenticated_user_id=12,
    )

    assert prepared == arguments


def test_original_arguments_are_not_modified():

    arguments = {
        "project_id": 5,
        "owner_id": 999,
    }

    prepare_tool_arguments(
        tool_name="get_project_details",
        arguments=arguments,
        authenticated_user_id=12,
    )

    assert arguments["owner_id"] == 999


def test_calendar_mutation_blocked_without_confirmation():

    with pytest.raises(PermissionError):

        validate_tool_confirmation(
            tool_name="delete_google_calendar_event",
            user_confirmed=False,
        )


def test_calendar_mutation_allowed_with_confirmation():

    validate_tool_confirmation(
        tool_name="create_google_calendar_event",
        user_confirmed=True,
    )


def test_read_only_tool_does_not_require_confirmation():

    validate_tool_confirmation(
        tool_name="get_project_details",
        user_confirmed=False,
    )


