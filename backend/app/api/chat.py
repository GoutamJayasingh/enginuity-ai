
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.dependencies.current_user import get_current_user

from app.models.user import User
from app.models.chat_message import ChatMessage

from app.schemas.chat import ChatRequest, ChatResponse

from app.services.chat_service import (
    get_or_create_conversation,
    get_conversation_history,
    save_chat_message,
    build_llm_messages,
    persist_llm_messages,
)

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

from app.services.tool_call_orchestrator import (
    run_tool_call_loop,
)

from app.services.retrieval_service import (
    retrieve_relevant_meeting_notes,
)

router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
)


@router.post(
    "",
    response_model=ChatResponse,
)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    # Step 1: Retrieve or create the conversation
    try:
        conversation = get_or_create_conversation(
            db=db,
            user_id=current_user.id,
            conversation_id=request.conversation_id,
            project_id=request.project_id,
            first_message=request.message,
        )

    except ValueError as exc:
        error_message = str(exc)

        error_status = (
            status.HTTP_404_NOT_FOUND
            if "not found" in error_message.lower()
            else status.HTTP_400_BAD_REQUEST
        )

        raise HTTPException(
            status_code=error_status,
            detail=error_message,
        )

    # Step 2: Save the user's message
    save_chat_message(
        db=db,
        conversation_id=conversation.id,
        role="user",
        content=request.message,
    )

    try:

        # Step 3: Load conversation history
        conversation_history = get_conversation_history(
            db=db,
            conversation_id=conversation.id,
        )

        # Step 4: Retrieve relevant meeting-note context
        retrieved_context = []

        if conversation.project_id is not None:

            retrieved_context = retrieve_relevant_meeting_notes(
                query=request.message,
                project_id=conversation.project_id,
                owner_id=current_user.id,
                db=db,
                n_results=5,
            )

        # Step 5: Prepare messages for Groq
        llm_messages = build_llm_messages(
            conversation_history=conversation_history,
            retrieved_context=retrieved_context,
        )

        # Remember where the current interaction begins.
        interaction_start_index = len(llm_messages)

        # Step 5: Connect to MCP and discover available tools
        async with connect_to_mcp_server(
            get_mcp_server_parameters()
        ) as session:

            mcp_tools = await discover_mcp_tools(session)

            groq_tools = convert_mcp_tools_to_groq_format(
                mcp_tools
            )

            # Step 6: Run the Groq tool-calling orchestrator
            assistant_response, updated_messages = (
                await run_tool_call_loop(
                    messages=llm_messages,
                    tools=groq_tools,
                    session=session,
                    authenticated_user_id=current_user.id,
                )
            )

        # Step 7: Persist only messages from this interaction.
        # Previous conversation messages are already stored.
        new_interaction_messages = updated_messages[
            interaction_start_index:
        ]

        persist_llm_messages(
            db=db,
            conversation_id=conversation.id,
            messages=new_interaction_messages,
        )

        # Step 8: Retrieve the final persisted assistant message
        final_message = (
            db.query(ChatMessage)
            .filter(
                ChatMessage.conversation_id == conversation.id,
                ChatMessage.role == "assistant",
            )
            .order_by(ChatMessage.id.desc())
            .first()
        )

        if not final_message:
            raise RuntimeError(
                "Assistant response was not persisted."
            )

        # Step 9: Return the API response
        return ChatResponse(
            conversation_id=conversation.id,
            message_id=final_message.id,
            role="assistant",
            content=assistant_response.content or "",
        )

    except PermissionError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit confirmation is required for this operation.",
        )

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to process the chat request.",
        )
