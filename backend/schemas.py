"""Validated API request and response schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    customer_id: str | None = Field(default=None, min_length=1, max_length=40)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    pin: str = Field(min_length=4, max_length=12)


class SessionResponse(BaseModel):
    session_id: str
    customer_id: str
    customer_name: str
    expires_at: datetime


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class SourceReference(BaseModel):
    type: str
    reference: str
    title: str | None = None
    section: str | None = None
    version: str | None = None


class PendingActionResponse(BaseModel):
    action_id: str
    type: str = "refund"
    item: str
    amount_minor: int
    currency: str
    reason: str
    expires_at: datetime


class ChatResponse(BaseModel):
    intent: str
    answer: str
    sources: list[SourceReference] = Field(default_factory=list)
    pending_action: PendingActionResponse | None = None


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    intent: str | None = None
    source_refs: list[dict[str, Any]] = Field(default_factory=list)
    created_at: datetime


class HistoryResponse(BaseModel):
    session_id: str
    messages: list[ConversationMessage]


class ActionResponse(BaseModel):
    status: str
    message: str
    refund_id: str | None = None
