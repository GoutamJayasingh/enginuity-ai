
import copy

from app.services.mcp_tool_policy import requires_owner_id


def convert_mcp_tools_to_groq_format(
    mcp_tools: list[dict],
) -> list[dict]:

    groq_tools = []

    for tool in mcp_tools:

        parameters = copy.deepcopy(
            tool["input_schema"]
        )

        # owner_id is controlled by the backend.
        # Never expose it as an LLM-supplied parameter.
        if requires_owner_id(tool["name"]):

            properties = parameters.get("properties", {})
            properties.pop("owner_id", None)

            required = parameters.get("required", [])

            parameters["required"] = [
                field
                for field in required
                if field != "owner_id"
            ]

        groq_tools.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": parameters,
            },
        })

    return groq_tools
