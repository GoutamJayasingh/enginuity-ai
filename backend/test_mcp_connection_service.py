
import pytest

from app.services.mcp_connection_service import (
    get_mcp_server_parameters,
)
from app.services.mcp_client_service import (
    connect_to_mcp_server,
    discover_mcp_tools,
)
from app.services.mcp_tool_adapter import (
    convert_mcp_tools_to_groq_format,
)

@pytest.mark.asyncio
async def test_mcp_server_connection():

    parameters = get_mcp_server_parameters()

    async with connect_to_mcp_server(parameters) as session:

        tools = await discover_mcp_tools(session)

        groq_tools = convert_mcp_tools_to_groq_format(tools)

        assert len(groq_tools) == len(tools)

        for tool in groq_tools:
            assert tool["type"] == "function"
            assert "name" in tool["function"]
            assert "parameters" in tool["function"]

        print(f"\nConverted {len(groq_tools)} tools for Groq.")

        assert isinstance(tools, list)
        assert len(tools) > 0

        print(f"\nDiscovered {len(tools)} MCP tools:")

        for tool in tools:
            print(f"- {tool['name']}")

    print("\nMCP server connection test passed!")
