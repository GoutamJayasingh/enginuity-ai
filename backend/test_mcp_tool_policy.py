
from app.services.mcp_tool_policy import (
    requires_owner_id,
    requires_confirmation,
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
