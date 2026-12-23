"""Shared LangGraph state."""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    session_id: str
    customer_id: str
    user_message: str
    intent: str
    entities: dict[str, Any]
    answer: str
    sources: list[dict[str, Any]]
    pending_action: dict[str, Any] | None
    error: str | None
