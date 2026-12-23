"""Small typed stdio MCP client adapter for integrations and independent testing."""

import asyncio
import json
import os
import secrets
import sys
from pathlib import Path

from backend.config import ROOT_DIR
from backend.database.repository import Repository


class MCPClient:
    """Call a local MCP tool over stdio; never accepts identity from model output."""

    def __init__(
        self, server_root: Path = ROOT_DIR, internal_token: str | None = None
    ):
        self.server_root = server_root
        self.internal_token = internal_token or secrets.token_urlsafe(32)

    async def call(self, tool_name: str, arguments: dict) -> object:
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError as exc:
            raise RuntimeError("Install requirements.txt to use the MCP client.") from exc
        server_env = {**os.environ, "PYTHONPATH": str(self.server_root)}
        if tool_name == "create_refund_request":
            arguments = {**arguments, "internal_token": self.internal_token}
            server_env["SUPPORT_INTERNAL_TOKEN"] = self.internal_token
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "backend.mcp_server"],
            env=server_env,
            cwd=str(self.server_root),
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                result = await asyncio.wait_for(
                    session.call_tool(tool_name, arguments), timeout=15
                )
        if result.isError:
            detail = "; ".join(
                content.text for content in result.content if getattr(content, "text", None)
            )
            raise RuntimeError(f"MCP tool {tool_name} failed: {detail or 'unknown tool error'}")
        values = []
        for content in result.content:
            if getattr(content, "text", None):
                try:
                    values.append(json.loads(content.text))
                except json.JSONDecodeError:
                    values.append(content.text)
        if not values:
            raise RuntimeError(f"MCP tool {tool_name} returned no result.")
        return values[0] if len(values) == 1 else values

    def call_sync(self, tool_name: str, arguments: dict) -> object:
        try:
            return asyncio.run(self.call(tool_name, arguments))
        except TimeoutError as exc:
            raise RuntimeError(f"MCP tool {tool_name} timed out.") from exc


class LocalMCPAdapter:
    """In-process typed adapter used by the API graph when stdio is not configured."""

    def __init__(self, repository: Repository):
        self.repository = repository

    def invoke(self, tool_name: str, arguments: dict) -> object:
        token = arguments.get("session_token")
        if tool_name in {
            "get_order_status",
            "list_customer_orders",
            "get_refund_context",
            "create_refund_request",
        } and not self.repository.get_session(token or ""):
            raise ValueError("Invalid or expired session.")
        if tool_name == "get_order_status":
            return self.repository.get_order(token, arguments["order_id"]) or {"not_found": True}
        if tool_name == "list_customer_orders":
            return self.repository.list_orders(token, arguments.get("limit", 5))
        if tool_name == "check_product_availability":
            return self.repository.find_products(arguments["query"])
        if tool_name == "get_refund_context":
            return self.repository.refund_context(
                token, arguments["order_id"], arguments.get("item_id")
            ) or {"not_found": True}
        if tool_name == "create_refund_request":
            pending = self.repository.get_pending_action(token, arguments["action_id"])
            if not pending or pending["status"] not in ("PENDING", "CONFIRMED"):
                raise ValueError("No matching pending confirmation exists.")
            return self.repository.confirm_refund(token, arguments["action_id"])
        raise ValueError(f"Unknown MCP tool: {tool_name}")


class MCPRepositoryAdapter:
    """Repository-shaped facade that routes agent data operations over stdio MCP."""

    def __init__(self, repository: Repository, client: MCPClient):
        self.repository = repository
        self.client = client

    def get_session(self, session_id: str) -> dict | None:
        return self.repository.get_session(session_id)

    def save_recent_orders(self, session_id: str, orders: list[dict]) -> None:
        self.repository.save_recent_orders(session_id, orders)

    def remember_order(self, session_id: str, order_id: str) -> None:
        self.repository.remember_order(session_id, order_id)

    def get_recent_order_ids(self, session_id: str) -> list[str]:
        return self.repository.get_recent_order_ids(session_id)

    def get_last_order_id(self, session_id: str) -> str | None:
        return self.repository.get_last_order_id(session_id)

    def get_history(self, session_id: str, limit: int = 100) -> list[dict]:
        return self.repository.get_history(session_id, limit)

    def get_order(self, session_id: str, order_id: str) -> dict | None:
        result = self.client.call_sync(
            "get_order_status", {"session_token": session_id, "order_id": order_id}
        )
        return None if result.get("not_found") else result

    def list_orders(self, session_id: str, limit: int = 5) -> list[dict]:
        return self.client.call_sync(
            "list_customer_orders", {"session_token": session_id, "limit": limit}
        )

    def find_products(self, query: str) -> list[dict]:
        return self.client.call_sync("check_product_availability", {"query": query})

    def refund_context(
        self, session_id: str, order_id: str, item_id: str | None = None
    ) -> dict | None:
        result = self.client.call_sync(
            "get_refund_context",
            {
                "session_token": session_id,
                "order_id": order_id,
                "item_id": item_id or "",
            },
        )
        return None if result.get("not_found") else result

    def create_pending_refund(self, session_id: str, context: dict, reason: str) -> dict:
        return self.client.call_sync(
            "prepare_refund_confirmation",
            {
                "session_token": session_id,
                "order_id": context["order_id"],
                "item_id": context["item_id"],
                "reason": reason,
            },
        )

    def get_refund_followup_context(self, session_id: str) -> dict | None:
        return self.repository.get_refund_followup_context(session_id)

    def save_refund_followup_context(
        self, session_id: str, awaiting: str, entities: dict
    ) -> None:
        self.repository.save_refund_followup_context(session_id, awaiting, entities)

    def clear_refund_followup_context(self, session_id: str) -> None:
        self.repository.clear_refund_followup_context(session_id)

    def get_latest_assistant_message(
        self, session_id: str, intent: str | None = None
    ) -> dict | None:
        return self.repository.get_latest_assistant_message(session_id, intent)

    def get_latest_supported_assistant_message(self, session_id: str) -> dict | None:
        return self.repository.get_latest_supported_assistant_message(session_id)
