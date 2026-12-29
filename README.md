# SlashIt MVP — Buy Bulk, Pay Small

A completely fresh, from-scratch group procurement platform built for **DevQuad Solutions** (initial pilot: **Obafemi Awolowo University (OAU), Ile-Ife, Nigeria**).

> **Note:** Built independently from any legacy SlashIt repository. Existing public landing pages, domains, and waitlist systems are untouched.

## Architecture

- **Frontend (`/frontend`):** React 18, TypeScript, Vite, Tailwind CSS, React Router, Lucide Icons.
  - Brand identity preserved: `#00DF82` primary green, `#F8FAFC` background, `#FF8C00` accent orange.
  - Mobile-first layout with responsive bottom tab navigation.
- **Backend (`/backend`):** Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic migrations, bcrypt password hashing, JWT auth (access + refresh tokens).
- **Database:** PostgreSQL 16 (production / Docker Compose). SQLite is supported for local development and automated tests.
- **Storage:** Pluggable `StorageBackend` abstraction (`app/core/storage.py`), defaulting to local disk (`/uploads`) for product images.
- **Payments:** Pluggable `PaymentProvider` abstraction (`app/services/payments.py`), defaulting to manual bank transfer verification against actual bank statement receipt.

## Folder Structure

```text
slashit/
├── docker-compose.yml          # PostgreSQL 16 + FastAPI + React
├── README.md
├── backend/
│   ├── alembic/                # Database migrations (initial_slashit_schema)
│   ├── app/
│   │   ├── api/v1/endpoints/   # auth.py, student.py, admin.py, attendant.py
│   │   ├── core/               # config.py, security.py, deps.py, storage.py
│   │   ├── db/                 # base.py, session.py, seed.py
│   │   ├── models/             # enums.py, entities.py (18 tables)
│   │   ├── schemas/            # Pydantic v2 request/response schemas
│   │   ├── services/           # audit.py, notifications.py, payments.py, pricing.py, serializers.py
│   │   └── main.py
│   ├── tests/
│   │   └── test_mvp_flows.py   # End-to-end procurement journey test
│   ├── .env.example
│   ├── Dockerfile
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── api/client.ts       # Fetch client with JWT injection + NGN/date helpers
    │   ├── components/         # AppShell, StatusBadge, ProgressBar
    │   ├── contexts/           # AuthContext
    │   ├── pages/
    │   │   ├── auth/           # LoginPage, RegisterPage, ForgotPasswordPage
    │   │   ├── student/        # StudentDashboard, OffersPage, OrdersPage, NotificationsPage
    │   │   ├── admin/          # AdminOverviewPage, AdminCyclesPage, AdminOrdersPage, AdminSetupPage
    │   │   └── attendant/      # AttendantDashboard
    │   ├── types/
    │   └── App.tsx
    ├── .env.example
    └── Dockerfile
```

## Key Business Rules Enforced Server-Side

1. **Request ≠ Order:** Submitting a product request records interest only and does not create a paid order.
2. **Confirmed Paid Target Separation:** Cycle progress (`confirmed_paid_quantity`) counts **only** orders with a verified `PAID` payment. Unpaid requests are tracked separately.
3. **Strict State Transitions:** Invalid cycle and order status jumps (e.g., marking an unpaid order as `READY_FOR_PICKUP` or `COLLECTED`) are rejected.
4. **Unit Economics Guard:** Negative contribution snapshots or offers are blocked unless an admin explicitly overrides them with a written reason recorded in `audit_logs`.
5. **Versioned Offers:** Publishing a new offer supersedes previous versions; students must explicitly accept terms before creating an order.
6. **No Duplicate Verification or Collection:** Double-verifying a payment or double-collecting an order returns `409 Conflict`.
7. **Backend RBAC & Scoping:** `STUDENT`, `ADMIN`, and `ATTENDANT` permissions are enforced in FastAPI dependencies. Attendants can only access orders for their assigned pickup locations and cannot modify pricing or financial records.

## Quickstart (Docker Compose + PostgreSQL)

```bash
cd slashit
docker compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Interactive OpenAPI Docs: `http://localhost:8000/api/v1/docs`

## Local Development (Without Docker)

### Backend
```bash
cd backend
cp .env.example .env
# Edit .env with your DATABASE_URL (PostgreSQL or sqlite:///./slashit_dev.db),
# JWT_SECRET_KEY, optional BANK_* details, and INITIAL_ADMIN_* credentials.
.venv/bin/alembic upgrade head
.venv/bin/python -m app.db.seed
.venv/bin/uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

## Running Automated Tests

```bash
cd backend
PYTHONPATH=. .venv/bin/pytest -v
```

`tests/test_mvp_flows.py` verifies the full student-to-collection journey: admin setup → cycle creation → student registration → request aggregation (separate from paid) → supplier quotation → negative margin block → unit economics calculation → offer v1 publication → offer acceptance → pending non-counting → unpaid pickup block → transfer submission → payment verification & duplicate block → status progression → attendant collection & duplicate block → feedback → CSV export → cross-user and RBAC security checks.

## Operational Guide

- **Admin setup:** Set `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD` in `backend/.env` before running `python -m app.db.seed`. Log in at `/login`, then visit **Setup & Staff** to configure pickup locations and create `ATTENDANT` accounts.
- **No fake business data:** `app/db/seed.py` seeds only the OAU campus record and the Rice (`kg`) product shell. Supplier quotations, selling prices, deadlines, bank details, and pickup locations remain fully configurable.
- **Student flow:** Register at `/register` → submit rice request on `/dashboard` → once offer is published, accept it on `/offers` → submit bank transfer reference on `/orders` → track status → collect at assigned location → submit feedback.
- **Attendant flow:** Log in with attendant account → `/attendant` → search by order reference (`SLI-...`), student name, or phone → verify identity → click **Confirm Collection** (or report an **Issue**).

## Before Live OAU Pilot (Configurable Items)

- Set production `JWT_SECRET_KEY`, `DATABASE_URL` (PostgreSQL), and `CORS_ORIGINS`.
- Configure `BANK_NAME`, `BANK_ACCOUNT_NAME`, and `BANK_ACCOUNT_NUMBER` (or implement a Paystack adapter in `app/services/payments.py`).
- Connect an email/WhatsApp delivery provider inside `app/services/notifications.py` (password recovery and offer notifications currently store in-app/DB records).
- Add an S3/R2 adapter in `app/core/storage.py` if deploying the backend on ephemeral container storage.
