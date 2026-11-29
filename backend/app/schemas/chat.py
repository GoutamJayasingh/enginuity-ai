
from pydantic import BaseModel, Field
from typing import Optional


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=10000,
    )

    conversation_id: Optional[int] = None

    project_id: Optional[int] = None


class ChatResponse(BaseModel):
    conversation_id: int

    message_id: int

    role: str = "assistant"

    content: str
