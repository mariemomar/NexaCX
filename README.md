# NexaCX

NexaCX is a multi-tenant customer operations platform. It combines a FastAPI backend and a React web app for customer, order, invoice, payment, refund, team, knowledge-base, and support-assistant workflows.

## What's included

- **Customer operations:** manage customer profiles, orders, order tracking, invoices, and payment transactions.
- **Support assistant:** answer customer questions using the workspace knowledge base and account data. Customer account access is protected by email OTP verification.
- **Refund handling:** the assistant can submit a refund request for human review. Authorized staff can approve or reject requests. The payments/refunds API also includes simulated transaction operations.
- **Workspace administration:** manage team invitations and members, and review a tenant-scoped audit trail of authenticated API mutations.
- **Reliability:** async SQLAlchemy with PostgreSQL, Qdrant for knowledge retrieval, and request idempotency for refund writes.

## Technology

| Area | Technology |
| --- | --- |
| API | Python, FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy async, Alembic |
| Assistant | LangGraph and configurable OpenAI or Cohere provider |
| Knowledge search | Qdrant |
| Web app | React, TypeScript, Vite, React Router |
| Tests and CI | pytest, GitHub Actions |

## Requirements

- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/)
- Node.js 20 or newer and npm
- Docker and Docker Compose for local PostgreSQL and Qdrant, or equivalent services
- An OpenAI or Cohere API key to use the assistant

## Local development

### 1. Start PostgreSQL and Qdrant

The provided Compose file starts PostgreSQL 15 and Qdrant:

```bash
docker compose -f docker/docker-compose.yml up -d
```

The local PostgreSQL credentials are defined in `docker/.env.postgres`.

### 2. Configure the backend

Copy `.env.example` to `.env`, then set at least the database URL, JWT secret, and token algorithm:

```dotenv
DATABASE_URL=postgresql+asyncpg://postgres:postgres_password@localhost:5432/nexacx_db
QDRANT_URL=http://localhost:6333
SECRET_KEY=replace-with-a-long-random-secret
TOKEN_ALGORITHM=HS256
```

To enable assistant responses, configure a provider and its credentials. For OpenAI, for example:

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=your-api-key
OPENAI_MODEL=your-model-name
```

Alternatively set `LLM_PROVIDER=cohere`, `COHERE_API_KEY`, and `COHERE_MODEL`. Keep real credentials in `.env` or a secret manager; do not commit them.

Install the Python dependencies and apply the database migrations:

```bash
uv sync --locked --extra dev
uv run alembic -c src/nexacx/db/alembic.ini.example upgrade head
```

Create the default roles and permissions, including the Manager `audit:read` permission:

```bash
uv run python -m src.nexacx.db.seed
```

The API also calls SQLAlchemy `create_all` during startup and ensures the default role names exist. Alembic remains the migration path for existing databases.

### 3. Run the API

```bash
uv run uvicorn src.nexacx.main:app --reload --host 0.0.0.0 --port 8000
```

The API is available at `http://localhost:8000`; interactive API docs are at `http://localhost:8000/docs`.

### 4. Run the web app

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api` requests to the API at port 8000. For a production build served by FastAPI from `/`, run `npm run build` in `frontend` before starting the API.

## Main API routes

All routes below are under `/api/v1`.

| Area | Routes |
| --- | --- |
| Authentication | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/me`, `/auth/accept-invite` |
| Customers | `/customers/` |
| Orders | `/orders/`, `/orders/{order_id}/tracking` |
| Invoices | `/invoices/`, `/invoices/customer/{customer_id}`, `/invoices/{invoice_id}/status` |
| Payments | `/payments/`, `/payments/simulate` |
| Refunds | `/refund/`, `/refund/approve`, `/refund/reject` |
| Team | `/team/`, `/team/invite`, `/team/delete` |
| Knowledge base | `/knowledge/`, `/knowledge/upload`, `/knowledge/query` |
| Customer chat | `/public/chat/`, `/public/chat/request-otp`, `/public/chat/verify-otp` |
| Audit | `/audit/events` |

Staff routes use bearer access tokens and permission checks. Customer chat uses the tenant widget key and, after verification, a separate customer chat-session token.

## Refunds and idempotency

There are two refund paths:

1. A customer asks the assistant for a refund. The workflow creates a `RefundRequest` in `pending_approval`; it does not issue a refund immediately. Staff review it with `POST /api/v1/refund/approve` or `/api/v1/refund/reject`.
2. An authorized staff user can use `POST /api/v1/refund/` to create a simulated refund against a successful payment transaction.

The direct refund endpoint and both staff decision endpoints require an `Idempotency-Key` header. Generate a unique key for a new operation and reuse that key only when retrying the same request. Reusing a key with a different payload returns `409 Conflict`. Assistant-submitted requests use a pending-request duplicate check in the refund workflow instead of this HTTP header.

## Audit trail

Authenticated `POST`, `PUT`, `PATCH`, and `DELETE` API calls are recorded with their actor, route, outcome, and timestamp. Refund, team, and knowledge writes also add domain-level details. Audit reads are scoped to the current tenant and require `audit:read`.

In the web app, open **Audit trail** from the navigation. The legacy `/admin/audit` path redirects to the same screen.

## Development notes

- The OTP email dispatch is not connected yet. In the current development flow, a generated code is printed by the API process.
- Team invitation email delivery is not connected yet. The invite endpoint returns an invitation token for development/testing; share it only through a secure channel.
- The payment and refund gateway behavior in this project is simulated. Connect a real provider before using it for actual transactions.
- The assistant requires a supported LLM provider and working Qdrant/PostgreSQL services.

## Tests and CI

Run the backend suite with:

```bash
uv run pytest
```

Run the frontend TypeScript check and production build with:

```bash
cd frontend
npm ci
npm run build
```

GitHub Actions runs backend tests on Python 3.10 and 3.12 and builds the frontend. Dependabot checks Python, npm, and GitHub Actions dependencies weekly.
