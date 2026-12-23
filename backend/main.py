"""FastAPI application for the fictional e-commerce support agent."""

import logging
import os
import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, status

from backend.agent.graph import build_graph
from backend.config import POLICY_DIR, database_path
from backend.database.models import connect, initialize_database
from backend.database.repository import Repository
from backend.database.seed import seed_database
from backend.mcp_client import LocalMCPAdapter, MCPClient, MCPRepositoryAdapter
from backend.rag.retriever import PolicyRetriever
from backend.schemas import (
    ActionResponse,
    ChatRequest,
    ChatResponse,
    HistoryResponse,
    SessionCreate,
    SessionResponse,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("support-agent")
DB_PATH = database_path()
repository = Repository(DB_PATH)
retriever = PolicyRetriever()
mcp_adapter = LocalMCPAdapter(repository)
mcp_client = MCPClient(internal_token=os.urandom(32).hex())
if os.getenv("MCP_TRANSPORT", "stdio").lower() == "stdio":
    agent_repository = MCPRepositoryAdapter(repository, mcp_client)
else:
    agent_repository = repository
graph = build_graph(agent_repository, retriever)


def invoke_mcp_tool(tool_name: str, arguments: dict):
    transport = os.getenv("MCP_TRANSPORT", "stdio").lower()
    if transport == "stdio":
        return mcp_client.call_sync(tool_name, arguments)
    if transport == "local":
        return mcp_adapter.invoke(tool_name, arguments)
    raise ValueError("MCP_TRANSPORT must be either 'stdio' or 'local'.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database(DB_PATH)
    seed_database(DB_PATH)
    yield


app = FastAPI(
    title="Demo Store AI Support Agent",
    description="Local simulated order, inventory, policy and refund support.",
    version="1.0.0",
    lifespan=lifespan,
)


def require_session(session_id: str) -> dict:
    session = repository.get_session(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or expired. Please sign in again.",
        )
    return session


def authenticated_session(
    x_session_id: str = Header(alias="X-Session-ID"),
) -> dict:
    return require_session(x_session_id)


@app.post("/sessions", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(payload: SessionCreate):
    if not payload.customer_id and not payload.name:
        raise HTTPException(status_code=422, detail="Provide a customer ID or name.")
    customer, ambiguous = repository.authenticate_customer(
        payload.customer_id, payload.name, payload.pin
    )
    if ambiguous:
        raise HTTPException(
            status_code=422,
            detail="That name matches multiple customers. Sign in with your customer ID.",
        )
    if not customer:
        raise HTTPException(status_code=401, detail="Customer ID/name or demo PIN is incorrect.")
    session = repository.create_session(customer["customer_id"])
    return {
        **session,
        "customer_name": customer["name"],
    }


@app.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, session: dict = Depends(authenticated_session)):
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=422, detail="Message must not be blank.")
    repository.save_message(session["session_id"], "user", message)
    try:
        result = graph.invoke(
            {
                "session_id": session["session_id"],
                "customer_id": session["customer_id"],
                "user_message": message,
            }
        )
    except Exception:
        logger.exception("Support workflow failed for session %s", session["session_id"][:8])
        answer = "I couldn't complete that request because a support service is unavailable. Please try again."
        repository.save_message(session["session_id"], "assistant", answer, "error")
        raise HTTPException(status_code=503, detail=answer)
    intent = result["intent"]
    sources = result.get("sources", [])
    answer = result.get("answer", "I couldn't complete that request.")
    pending = result.get("pending_action")
    repository.save_message(session["session_id"], "assistant", answer, intent, sources)
    return {
        "intent": intent,
        "answer": answer,
        "sources": sources,
        "pending_action": pending,
    }


@app.get("/sessions/{session_id}/messages", response_model=HistoryResponse)
def get_messages(session_id: str, session: dict = Depends(authenticated_session)):
    if session_id != session["session_id"]:
        raise HTTPException(status_code=403, detail="This session does not belong to you.")
    return {"session_id": session_id, "messages": repository.get_history(session_id)}


@app.post("/actions/{action_id}/confirm", response_model=ActionResponse)
def confirm_action(action_id: str, session: dict = Depends(authenticated_session)):
    pending = repository.get_pending_action(session["session_id"], action_id)
    if not pending:
        raise HTTPException(status_code=404, detail="Pending confirmation was not found.")
    if pending["status"] not in ("PENDING", "CONFIRMED"):
        raise HTTPException(status_code=409, detail="Pending confirmation is no longer active.")
    try:
        result = invoke_mcp_tool(
            "create_refund_request",
            {"session_token": session["session_id"], "action_id": action_id},
        )
    except RuntimeError:
        logger.exception("MCP confirmation failed for session %s", session["session_id"][:8])
        raise HTTPException(
            status_code=503,
            detail="Refund confirmation service is unavailable. No success was reported.",
        )
    messages = {
        "CONFIRMED": (
            "Refund request recorded as REQUESTED. No money was transferred.",
            result.get("refund_id"),
        ),
        "EXPIRED": ("This confirmation expired. No request was created.", None),
        "INELIGIBLE": ("Eligibility changed and the request was not created.", None),
        "CANCELLED": ("This pending request was cancelled.", None),
        "NOT_FOUND": ("Pending confirmation was not found.", None),
    }
    message, refund_id = messages.get(
        result["status"], ("This request cannot be confirmed.", None)
    )
    status_code = 200 if result["status"] == "CONFIRMED" else 409
    if status_code != 200:
        raise HTTPException(status_code=status_code, detail=message)
    repository.save_message(session["session_id"], "assistant", message, "refund_request")
    return {"status": result["status"], "message": message, "refund_id": refund_id}


@app.post("/actions/{action_id}/cancel", response_model=ActionResponse)
def cancel_action(action_id: str, session: dict = Depends(authenticated_session)):
    action = repository.get_pending_action(session["session_id"], action_id)
    if not action or action["status"] != "PENDING":
        raise HTTPException(status_code=404, detail="Pending confirmation was not found.")
    if not repository.cancel_pending_action(session["session_id"], action_id):
        raise HTTPException(status_code=409, detail="Pending confirmation is no longer active.")
    message = "Refund request cancelled. No refund record was created."
    repository.save_message(session["session_id"], "assistant", message, "refund_request")
    return {"status": "CANCELLED", "message": message}


@app.get("/actions/pending")
def get_pending_action(session: dict = Depends(authenticated_session)):
    return {"pending_action": repository.get_active_pending_action(session["session_id"])}


@app.get("/health")
def health():
    try:
        with connect(DB_PATH) as connection:
            connection.execute("SELECT 1").fetchone()
    except (OSError, sqlite3.Error):
        logger.exception("Health check failed")
        raise HTTPException(status_code=503, detail="Application dependencies are unavailable.")
    return {"status": "ok", "database": "ready", "policies": POLICY_DIR.is_dir()}
