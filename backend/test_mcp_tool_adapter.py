
from app.services.mcp_tool_adapter import (
    convert_mcp_tools_to_groq_format,
)


sample_mcp_tools = [
    {
        "name": "get_project_details",
        "description": "Retrieve project details.",
        "input_schema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "integer"
                },
                "owner_id": {
                    "type": "integer"
                },
            },
            "required": [
                "project_id",
                "owner_id",
            ],
        },
    },
]

groq_tools = convert_mcp_tools_to_groq_format(
    sample_mcp_tools
)

assert len(groq_tools) == 1

tool = groq_tools[0]

assert tool["type"] == "function"

assert (
    tool["function"]["name"]
    == "get_project_details"
)

assert (
    tool["function"]["description"]
    == "Retrieve project details."
)

assert (
    tool["function"]["parameters"]
    == sample_mcp_tools[0]["input_schema"]
)

print("MCP Tool Adapter test passed!")
