
from mcp import ClientSession

from app.services.mcp_client_service import execute_mcp_tool
from app.services.mcp_tool_policy import (
    prepare_tool_arguments,
    validate_tool_confirmation,
)

from app.services.llm_tool_call_service import (
    build_tool_response_message,
)

async def execute_secured_mcp_tool(
    session: ClientSession,
    tool_name: str,
    arguments: dict,
    authenticated_user_id: int,
    user_confirmed: bool = False,
):

    # Validate confirmation before execution
    validate_tool_confirmation(
        tool_name=tool_name,
        user_confirmed=user_confirmed,
    )

    # Inject trusted authenticated user context
    prepared_arguments = prepare_tool_arguments(
        tool_name=tool_name,
        arguments=arguments,
        authenticated_user_id=authenticated_user_id,
    )

    # Execute MCP tool
    result = await execute_mcp_tool(
        session=session,
        tool_name=tool_name,
        arguments=prepared_arguments,
    )

    return result


async def execute_mcp_tool_calls(
    session: ClientSession,
    tool_calls: list[dict],
    authenticated_user_id: int,
) -> list[dict]:

    tool_messages = []

    for tool_call in tool_calls:

        result = await execute_secured_mcp_tool(
            session=session,
            tool_name=tool_call["name"],
            arguments=tool_call["arguments"],
            authenticated_user_id=authenticated_user_id,
        )

        tool_message = build_tool_response_message(
            tool_call_id=tool_call["id"],
            tool_result=result,
        )

        tool_messages.append(tool_message)

    return tool_messages

