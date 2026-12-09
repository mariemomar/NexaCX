# NexaCX Billing & Refund Assistant

A multi-tenant customer support backend built with **FastAPI**, **Async SQLAlchemy** and **PyJWT**. It handles invoice and payment lookups, OTP-gated account access, and human-approved refund requests.

---

## Architecture & Domain Model

* **Multi-Tenant Isolation:** Every database lookup and write is scoped by `tenant_id` and `customer_id` derived from verified JWT claims on the backend—never from LLM-supplied IDs or request bodies.
* **Invoice-First Payment Lookups:** `Payment` records link to `Invoice` via `invoice_id`, and `Invoice` owns `customer_id` and `tenant_id`. Payment status checks resolve through `Invoice` rather than `Order`.
* **Human-in-the-Loop Refunds:** The assistant cannot issue direct refunds. Instead, `request_refund` creates a `RefundRequest` in `pending_approval` status for review and decision (`approved` / `rejected`) by authorized billing staff holding `writing:billing`.
* **Async SQLAlchemy Safety:** Relationships use `lazy="raise"` and explicit eager loading (`selectinload`) to avoid accidental synchronous lazy loads in `AsyncSession`.

---

## Implemented Tools & Endpoints

### LLM Tool Calling 
* `check_payment_status(invoice_id?, payment_id?)`: Looks up payment status via `Payment -> Invoice` ownership checks, falls back to the customer's latest invoice/payment when IDs are omitted, and distinguishes unpaid invoices with no payment attempt yet.
* `get_invoice(invoice_id?)`: Retrieves invoice details scoped to `(tenant_id, customer_id)`, defaulting to the customer's most recent invoice.
* `request_refund(reason, invoice_id?, order_id?)`: Validates non-empty reason and UUIDs, resolves or verifies target records, enforces paid invoice eligibility (`paid`, `settled`, `completed`), prevents duplicate `pending_approval` requests, and queues a `RefundRequest`.
* `get_refund_status(refund_id?, invoice_id?, order_id?)`: Checks refund request status, amount, currency, reason, and reviewer notes/timestamps, defaulting to the latest request.

### Agent Review Router (`/api/v1/agent/refund-requests`)
* `GET /api/v1/agent/refund-requests`: Lists refund requests for the agent's `tenant_id` with optional `status`, `customer_id`, and `invoice_id` filters plus pagination.
* `GET /api/v1/agent/refund-requests/{request_id}`: Fetches detailed request state with eager-loaded `invoice` and `customer` relations.
* `POST /api/v1/agent/refund-requests/{request_id}/decision`: Approves or rejects a `pending_approval` request using row locking (`with_for_update()`), enforcing `writing:billing`, and recording `reviewed_by_id`, `reviewer_note`, and `reviewed_at`.

---

## Project Structure

```text
src/nexacx/
├── db/
│   ├── models.py          # RefundRequest, Invoice, Payment, Order, Customer, Tenant
│   └── session.py         # AsyncEngine, async_sessionmaker, get_db dependency
├── tools/
│   ├── schemas.py         # Cohere V2 tool definitions & Pydantic input models
│   ├── billing_tools.py   # execute_check_payment_status, execute_get_invoice
│   ├── refund_tools.py    # execute_request_refund, execute_get_refund_status
│   └── dispatcher.py      # Auth/OTP gate & tool execution router (run_tool_call)
└── routers/
    ├── chat.py            # Customer chat widget endpoint (message + widget_key + JWT)
    └── agent_refunds.py   # Staff queue & writing:billing approval endpoints

```

## running the app 
```bash
uv run uvicorn src.nexacx.main:app --reload
```

## Audit trail and idempotency

Apply the Alembic migration with `uv run alembic upgrade head`. Manager accounts receive `audit:read` after running the permission seeder (`uv run python -m src.nexacx.db.seed`). The audit console is available at `/admin/audit`; it uses the signed-in manager's bearer token and returns only events for that manager's tenant. Authenticated API mutations are logged with their path, outcome, actor, and timestamp; refund, team, and knowledge writes also include domain details. Refund creation and refund approval/rejection require an `Idempotency-Key` header. Repeating the same key and request replays the stored response; reusing a key with a different request returns `409`.

## Web application

The web client is a React + TypeScript application built with Vite and React Router. For frontend development, run FastAPI in one terminal and then:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`; Vite proxies `/api` requests to FastAPI on port 8000. To build the frontend for FastAPI to serve from `/`, run `npm run build` in `frontend` first. The console includes sign-in and workspace registration, an overview, customer/order/invoice/payment/refund management, team membership, knowledge uploads, audit history, and an assistant chat/OTP preview. Access tokens refresh automatically while the refresh token remains valid.

## GitHub Actions

The CI workflow runs the backend test suite and Python syntax check on Python 3.10 and 3.12, and type-checks/builds the React frontend. Dependabot checks Python, npm, and GitHub Actions dependencies weekly.


alembic
## check changes and do a version
```bash
uv run alembic revision --autogenerate -m ""

```
## To apply the migration to your database: Run:
```bash
uv run alembic upgrade head
```

## run seed
```bash
uv run python -m src.nexacx.db.seed
```

