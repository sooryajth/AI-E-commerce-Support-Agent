"""Local stdio MCP server exposing authenticated, typed support tools."""

import hmac
import os

from backend.config import database_path
from backend.database.models import initialize_database
from backend.database.repository import Repository
from backend.database.seed import seed_database
from backend.refund_rules import evaluate_refund


def create_mcp_server():
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise RuntimeError("Install requirements.txt to run the MCP server.") from exc

    path = database_path()
    initialize_database(path)
    seed_database(path)
    repository = Repository(path)
    server = FastMCP("demo-store-support")

    def require_session(session_token: str) -> dict:
        session = repository.get_session(session_token)
        if not session:
            raise ValueError("Invalid or expired session.")
        return session

    @server.tool()
    def get_order_status(session_token: str, order_id: str) -> dict:
        """Return a customer's order status when it belongs to the validated session."""
        require_session(session_token)
        order = repository.get_order(session_token, order_id)
        return order or {"not_found": True}

    @server.tool()
    def list_customer_orders(session_token: str, limit: int = 5) -> list[dict]:
        """List recent orders belonging to the validated customer session."""
        require_session(session_token)
        return repository.list_orders(session_token, limit)

    @server.tool()
    def check_product_availability(query: str) -> list[dict]:
        """Search product names or SKUs and return current stock records."""
        return repository.find_products(query)

    @server.tool()
    def get_refund_context(session_token: str, order_id: str, item_id: str = "") -> dict:
        """Return refund facts only for an item owned by the validated customer."""
        require_session(session_token)
        context = repository.refund_context(session_token, order_id, item_id or None)
        return context or {"not_found": True}

    @server.tool()
    def prepare_refund_confirmation(
        session_token: str, order_id: str, item_id: str, reason: str
    ) -> dict:
        """Create a short-lived confirmation only for a currently eligible owned item."""
        require_session(session_token)
        context = repository.refund_context(session_token, order_id, item_id)
        if not context:
            raise ValueError("Refund item was not found for this customer.")
        decision = evaluate_refund(context)
        if not decision["eligible"]:
            raise ValueError(f'Refund is not eligible: {decision["reason"]}')
        return repository.create_pending_refund(session_token, context, reason)

    @server.tool()
    def create_refund_request(
        session_token: str, action_id: str, internal_token: str
    ) -> dict:
        """Execute a pending refund only after an explicit UI confirmation."""
        expected_token = os.getenv("SUPPORT_INTERNAL_TOKEN", "")
        if not expected_token or not hmac.compare_digest(internal_token, expected_token):
            raise ValueError("Refund execution requires backend confirmation.")
        require_session(session_token)
        action = repository.get_pending_action(session_token, action_id)
        if not action or action["status"] not in ("PENDING", "CONFIRMED"):
            raise ValueError("No matching pending confirmation exists.")
        return repository.confirm_refund(session_token, action_id)

    return server


if __name__ == "__main__":
    create_mcp_server().run(transport="stdio")
