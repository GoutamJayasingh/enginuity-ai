
def convert_mcp_tools_to_groq_format(
    mcp_tools: list[dict],
) -> list[dict]:

    groq_tools = []

    for tool in mcp_tools:

        groq_tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool["input_schema"],
            },
        })

    return groq_tools
