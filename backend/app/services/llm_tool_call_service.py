
import json
from typing import Any


def parse_tool_calls(
    tool_calls: list[Any] | None,
) -> list[dict]:

    parsed_tool_calls = []

    for tool_call in tool_calls or []:

        if hasattr(tool_call, "model_dump"):
            call_data = tool_call.model_dump(
                exclude_none=True
            )
        else:
            call_data = tool_call

        function = call_data.get("function", {})

        tool_id = call_data.get("id")
        tool_name = function.get("name")
        raw_arguments = function.get("arguments", "{}")

        if not tool_id or not tool_name:
            raise ValueError(
                "Invalid tool call: missing ID or function name."
            )

        try:
            arguments = (
                json.loads(raw_arguments)
                if isinstance(raw_arguments, str)
                else raw_arguments
            )
        except (json.JSONDecodeError, TypeError):
            raise ValueError(
                f"Invalid JSON arguments for tool: {tool_name}"
            )

        if not isinstance(arguments, dict):
            raise ValueError(
                f"Tool arguments must be a JSON object: {tool_name}"
            )

        parsed_tool_calls.append({
            "id": tool_id,
            "name": tool_name,
            "arguments": arguments,
        })

    return parsed_tool_calls


def build_assistant_tool_call_message(
    assistant_message: Any,
) -> dict:

    if hasattr(assistant_message, "model_dump"):
        message_data = assistant_message.model_dump(
            exclude_none=True
        )
    else:
        message_data = dict(assistant_message)

    assistant_message_data = {
        "role": "assistant",
        "content": message_data.get("content"),
    }

    tool_calls = message_data.get("tool_calls") or []

    if tool_calls:
        serialized_tool_calls = []

        for tool_call in tool_calls:

            if hasattr(tool_call, "model_dump"):
                call_data = tool_call.model_dump(
                    exclude_none=True
                )
            else:
                call_data = tool_call

            function = call_data.get("function", {})

            serialized_tool_calls.append({
                "id": call_data["id"],
                "type": call_data.get("type", "function"),
                "function": {
                    "name": function["name"],
                    "arguments": function["arguments"],
                },
            })

        assistant_message_data["tool_calls"] = (
            serialized_tool_calls
        )

    return assistant_message_data


def build_tool_response_message(
    tool_call_id: str,
    tool_result: Any,
) -> dict:

    if not tool_call_id:
        raise ValueError(
            "Tool call ID is required."
        )

    if hasattr(tool_result, "model_dump"):
        result_data = tool_result.model_dump(
            exclude_none=True
        )
    elif isinstance(tool_result, dict):
        result_data = tool_result
    else:
        result_data = {
            "result": str(tool_result)
        }

    content = json.dumps(
        result_data,
        ensure_ascii=False,
        default=str,
    )

    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": content,
    }
