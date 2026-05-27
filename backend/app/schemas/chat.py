"""Chat schemas."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.chat import ChatRole


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class ChatSessionCreate(BaseModel):
    title: str = Field(default="New conversation", max_length=255)


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: ChatRole
    content: str
    created_at: datetime


class ChatAskIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)


class ChatAskOut(BaseModel):
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    retrieved_context: str | None = None


class FridgeIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    max_cal: float = Field(default=500, gt=0)
