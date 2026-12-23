# AI E-commerce Support Agent

A local capstone demo for conversational, source-backed order and product support, policy answers, and explicitly confirmed simulated refund requests. Store-specific answers use customer-scoped database records or policy documents and show their sources; when the evidence is missing, the assistant says it cannot verify the answer. Orders, customers, and refunds are synthetic. **No payment is taken and no money is transferred.**

## Requirements and setup

- Python 3.11 or newer
- Groq API key and internet access for LLM-based classification and conversational answers
- Chroma/Hugging Face dependencies download the local embedding model on first policy indexing

From the project directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in `.env` to enable structured classification. Leave it blank to use the local classifier. `GROQ_MODEL` is configurable; no paid fallback is configured. The agent falls back to local classification on provider errors and records a warning without exposing the key.

Seeded demo accounts use PIN `1234`; for example, sign in with `CUST-0001`. The PIN is stored as a PBKDF2 hash. This demo PIN is intentionally shared among synthetic accounts and is not production authentication.

## Run the application

In separate terminals, from the project directory:

```powershell
python -m backend.database.seed
python -m uvicorn backend.main:app --reload
```

Open another terminal and launch the Streamlit UI:

```powershell
python -m streamlit run frontend/app.py
```

The UI defaults to `http://127.0.0.1:8000`. Set `SUPPORT_API_URL` if the API runs elsewhere. FastAPI's interactive API documentation is at `http://127.0.0.1:8000/docs`.

The API initializes and seeds the SQLite database on startup. By default it is `data/store.db`; override it with a SQLite URL in `DATABASE_URL`, for example `sqlite:///./data/local-demo.db`. SQLite foreign keys are enabled for every connection. Do not expose this demo service to the public internet.

## MCP tools

The local MCP server uses stdio and can be run by an MCP-compatible client as `python -m backend.mcp_server` from this project directory. It exposes:

- `get_order_status`
- `list_customer_orders`
- `check_product_availability`
- `get_refund_context`
- `prepare_refund_confirmation`
- `create_refund_request`

Private tools require the server-managed session token. By default FastAPI's agent uses the stdio MCP client for order, product and refund operations; set `MCP_TRANSPORT=local` to use the same validated in-process repository adapter instead. Confirmation and refund writes always go through a tool adapter. The frontend never calls MCP tools directly. No tool accepts an LLM-supplied customer identity.

## Policy retrieval

Fictional, versioned demo policies live in `data/policies/`. Without a vector index, the retriever uses a local keyword fallback over those policy files. Build a persistent Chroma index with local Hugging Face embeddings when the indexing extras are installed:

```powershell
python -m backend.rag.ingest
```

The vector index lives under `data/chroma/` and is ignored by Git. Re-run ingestion after editing policy documents. Refund eligibility uses `data/policies/refund_rules.json` and fails closed if the rule version does not match the policy version.

## API contract

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/sessions` | Verify demo identity and create a server-side session |
| `POST` | `/chat` | Process one supported customer query |
| `GET` | `/sessions/{session_id}/messages` | Read history for the authenticated session |
| `POST` | `/actions/{action_id}/confirm` | Recheck eligibility and create a `REQUESTED` record |
| `POST` | `/actions/{action_id}/cancel` | Cancel a pending refund confirmation |
| `GET` | `/actions/pending` | Restore a live pending confirmation after refresh |
| `GET` | `/health` | Check application/database readiness |

Send the opaque session ID in the `X-Session-ID` header on authenticated requests. Refund confirmation is a separate action from chat; asking about a refund only creates a 15-minute pending action. Confirmation rechecks ownership, delivery, policy version, return window and remaining quantity inside a SQLite write transaction. Repeating a confirmed action returns the original refund reference. Refund records are `REQUESTED`, never represented as transferred.

## Architecture

```mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI and Pydantic]
    API --> GRAPH[LangGraph routing]
    GRAPH --> CLASSIFIER[LangChain and optional Groq]
    GRAPH --> TOOLS[Typed support tools]
    TOOLS --> DB[(SQLite)]
    GRAPH --> RAG[Policy retriever]
    DOCS[Versioned Markdown policies] --> EMB[Local sentence-transformer embeddings]
    EMB --> CHROMA[(ChromaDB)]
    RAG --> CHROMA
    MCP[MCP stdio server] --> TOOLS
    GRAPH --> RULES[Deterministic refund rules]
```

The compiled LangGraph routes one actionable intent per turn. Explanatory and other conversational questions can use recent chat context plus relevant customer-scoped order/inventory records and policy sections as evidence for Groq; matching evidence is shown with the answer. If evidence is missing, the assistant must say it cannot verify a store-specific fact. If LangGraph is unavailable, the same handlers run through a dependency-free local graph, which is useful for focused tests. The database, policy files and local classifier do not require external services.

## Tests and evaluation

Run focused deterministic tests:

```powershell
python -m unittest discover -s tests -v
```

The tests cover intent extraction, grounded conversational evidence, multi-intent clarification, seeded record counts, customer ownership, product stock, policy source versions, and refund confirmation/cancellation/idempotency. They do not measure the PRD's proposed 90% model accuracy or 8-second latency target; those require a labeled evaluation set and a configured Groq account. Add evaluation results before presenting those targets as achieved.

Latest local verification (2026-12-23): `python -m pytest -q` — **28 passed**. The grounded-answer tests use a mocked response model; live Groq inference is not exercised by the automated suite.

## Security and scope

- The demo PIN is not production authentication; sessions expire after `SESSION_TTL_HOURS` (12 by default).
- SQL is parameterized and LLM output never determines SQL or trusted identity.
- Retrieved/customer text is treated as untrusted input.
- The local service has no real payment, courier, ticketing, or production authentication integration.
- Avoid logging conversation content or secrets in deployment logs. Use a stronger identity provider and security review before any real customer data or deployment.
