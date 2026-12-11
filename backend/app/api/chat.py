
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

from app.schemas.chat import ChatRequest, ChatResponse

from app.services.chat_service import (
    get_or_create_conversation,
    get_conversation_history,
    save_chat_message,
)

from app.agents.graph_builder import create_agent_graph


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

    # Step 1: Retrieve or create the conversation.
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

    try:

        # Step 2: Save the user's message.
        save_chat_message(
            db=db,
            conversation_id=conversation.id,
            role="user",
            content=request.message,
        )

        # Step 3: Load conversation history.
        conversation_history = get_conversation_history(
            db=db,
            conversation_id=conversation.id,
        )

        # Remove the current user message because LangGraph
        # receives it separately through user_message.
        if (
            conversation_history
            and conversation_history[-1]["role"] == "user"
            and conversation_history[-1]["content"] == request.message
        ):
            conversation_history = conversation_history[:-1]

        # Step 4: Build the LangGraph workflow.
        agent_graph = create_agent_graph(db)

        # Step 5: Prepare the authenticated graph state.
        initial_state = {
            "user_message": request.message,
            "conversation_history": conversation_history,
            "authenticated_user_id": current_user.id,
            "project_id": conversation.project_id,
            "selected_agents": [],
            "executed_agents": [],
            "agent_results": {},
            "agent_status": {},
            "agent_errors": {},
        }

        # Step 6: Execute the multi-agent workflow.
        graph_result = await agent_graph.ainvoke(
            initial_state
        )

        final_response = graph_result.get("final_response")

        if (
            not isinstance(final_response, str)
            or not final_response.strip()
        ):
            raise RuntimeError(
                "LangGraph did not produce a valid assistant response."
            )

        # Step 7: Persist the final assistant response.
        assistant_message = save_chat_message(
            db=db,
            conversation_id=conversation.id,
            role="assistant",
            content=final_response.strip(),
        )

        # Step 8: Return the existing API response format.
        return ChatResponse(
            conversation_id=conversation.id,
            message_id=assistant_message.id,
            role="assistant",
            content=final_response.strip(),
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to process the chat request.",
        )
