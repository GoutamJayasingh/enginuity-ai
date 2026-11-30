
from mcp import ClientSession

from app.services.llm_service import generate_llm_response

from app.services.llm_tool_call_service import (
    parse_tool_calls,
    build_assistant_tool_call_message,
)

from app.services.mcp_execution_service import (
    execute_mcp_tool_calls,
)


async def run_tool_call_loop(
    messages: list[dict],
    tools: list[dict],
    session: ClientSession,
    authenticated_user_id: int,
    max_iterations: int = 5,
) -> tuple[object, list[dict]]:

    for _ in range(max_iterations):

        response = await generate_llm_response(
            messages=messages,
            tools=tools,
        )

        assistant_message = response.choices[0].message

        parsed_tool_calls = parse_tool_calls(
            assistant_message.tool_calls
        )

        # No more tool calls: Groq has generated its final response.
        if not parsed_tool_calls:
            messages.append({
                "role": "assistant",
                "content": assistant_message.content,
            })

            return assistant_message, messages

        # Preserve the assistant's original tool-call request.
        assistant_tool_message = (
            build_assistant_tool_call_message(
                assistant_message
            )
        )

        messages.append(assistant_tool_message)

        # Execute all requested MCP tools securely.
        tool_messages = await execute_mcp_tool_calls(
            session=session,
            tool_calls=parsed_tool_calls,
            authenticated_user_id=authenticated_user_id,
        )

        # Add tool results to the conversation.
        messages.extend(tool_messages)

    raise RuntimeError(
        "Maximum tool-calling iterations exceeded."
    )
