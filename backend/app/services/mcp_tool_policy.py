
OWNER_SCOPED_TOOLS = {
    "get_project_details",
    "get_all_projects",
    "get_project_sprints",
    "get_project_meetings",
    "get_meeting_decisions",
    "get_meeting_action_items",
    "get_meeting_blockers",
    "get_meeting_risks",
    "get_project_github_repositories",
    "get_github_commits",
    "get_github_analytics",
    "get_github_pull_request_analytics",
}


CONFIRMATION_REQUIRED_TOOLS = {
    "create_google_calendar_event",
    "update_google_calendar_event",
    "delete_google_calendar_event",
}


def requires_owner_id(tool_name: str) -> bool:
    return tool_name in OWNER_SCOPED_TOOLS


def requires_confirmation(tool_name: str) -> bool:
    return tool_name in CONFIRMATION_REQUIRED_TOOLS
