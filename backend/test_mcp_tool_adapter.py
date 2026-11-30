
from copy import deepcopy

from app.services.mcp_tool_adapter import (
    convert_mcp_tools_to_groq_format,
)


def test_owner_id_is_removed_from_groq_schema():

    mcp_tools = [
        {
            "name": "get_project_details",
            "description": "Retrieve project details.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "project_id": {"type": "integer"},
                    "owner_id": {"type": "integer"},
                },
                "required": ["project_id", "owner_id"],
            },
        }
    ]

    original_tools = deepcopy(mcp_tools)

    groq_tools = convert_mcp_tools_to_groq_format(mcp_tools)

    parameters = groq_tools[0]["function"]["parameters"]

    assert "owner_id" not in parameters["properties"]
    assert "owner_id" not in parameters["required"]
    assert "project_id" in parameters["properties"]

    assert mcp_tools == original_tools


def test_non_owner_scoped_tool_remains_unchanged():

    mcp_tools = [
        {
            "name": "get_jira_projects_mcp",
            "description": "Retrieve Jira projects.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "max_results": {"type": "integer"},
                },
                "required": ["max_results"],
            },
        }
    ]

    groq_tools = convert_mcp_tools_to_groq_format(mcp_tools)

    parameters = groq_tools[0]["function"]["parameters"]

    assert "max_results" in parameters["properties"]
    assert parameters["required"] == ["max_results"]


def test_tool_adapter_preserves_function_format():

    mcp_tools = [
        {
            "name": "get_server_status",
            "description": "Check MCP server status.",
            "input_schema": {
                "type": "object",
                "properties": {},
            },
        }
    ]

    groq_tools = convert_mcp_tools_to_groq_format(mcp_tools)

    assert len(groq_tools) == 1
    assert groq_tools[0]["type"] == "function"
    assert (
        groq_tools[0]["function"]["name"]
        == "get_server_status"
    )

    print("MCP Tool Adapter security tests passed!")
