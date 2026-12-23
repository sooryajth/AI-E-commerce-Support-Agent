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

## Streamlit Community Cloud deployment

Streamlit Community Cloud starts the Streamlit entry point only; it does not start the FastAPI API or a separate MCP service. Deploy the Streamlit frontend with `frontend/app.py` as the app file and leave `requirements.txt` at the repository root.

In the Streamlit app's **Settings → Secrets**, set the URL of a separately hosted FastAPI service:

```toml
SUPPORT_API_URL = "https://your-public-api-host"
```

The URL must be reachable from Streamlit Cloud. Local runs continue to use `SUPPORT_API_URL` from the process environment or `.env`, falling back to `http://127.0.0.1:8000`.

### Render FastAPI service

Create a Render **Web Service** from the same repository, with the repository root as its root directory. For the lower-memory keyword-RAG configuration, use:

**Build Command** (API-only dependencies, avoiding the optional embedding stack)

```sh
pip install -r requirements-render.txt
```

**Start Command**

```sh
uvicorn backend.main:app --host 0.0.0.0 --port $PORT
```

Set Render's health check path to `/health`. The endpoint checks a live SQLite connection without running schema creation on every probe. `requirements-render.txt` omits Streamlit and the optional Chroma/Hugging Face embedding stack; the current repository has no persisted Chroma index, so policy lookup uses the existing keyword fallback. For semantic Chroma retrieval, use `pip install -r requirements.txt` instead, attach persistent storage, and run `python -m backend.rag.ingest` once after the storage is mounted. The embedding model downloads on first use and needs additional memory; do not run ingestion on every cold start.

Set `GROQ_API_KEY` and, optionally, `GROQ_MODEL` as Render environment variables or backend-host secrets; do not put the Groq key in Streamlit secrets. Without a key, the backend retains its local fallback behavior.

The API initializes and seeds SQLite on startup. On Render's ephemeral filesystem, demo customers are recreated after a restart, but conversation and refund history can be lost. For persistence, attach a disk mounted at `/var/data` and set `DATABASE_URL=sqlite:////var/data/store.db`; this SQLite MVP should run as a single backend instance. To persist Chroma as well, set `CHROMA_PERSIST_DIR=/var/data/chroma`. Render plans without persistent disks will not preserve either file across restarts.

The default `MCP_TRANSPORT=stdio` starts the MCP server as a child process of FastAPI when a tool is called. `requirements-render.txt` includes the MCP SDK, and the client sets the child process working directory and `PYTHONPATH` to the repository root. No separate MCP service is needed, but the Render service must permit child processes. `MCP_TRANSPORT=local` is an existing in-process fallback if a host disallows subprocesses; it bypasses MCP transport.

Render free services may sleep and incur cold starts. Login waits up to 60 seconds for the session request; if the host takes longer, retry after it wakes. No successful Render or Streamlit Cloud deployment is implied by these instructions.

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

The vector index defaults to `data/chroma/` and is ignored by Git; set `CHROMA_PERSIST_DIR` to use a persistent mount. Re-run ingestion after editing policy documents. Refund eligibility uses `data/policies/refund_rules.json` and fails closed if the rule version does not match the policy version.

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
