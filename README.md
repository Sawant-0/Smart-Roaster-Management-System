# Smart Roster Management System

A full-stack enterprise workforce scheduling and resource allocation platform designed for multi-brand D2C operations teams. It pairs a **deterministic constraint-based Python scheduling engine** and **real-time conflict detector** with a **React + Tailwind CSS** operations console backed by **FastAPI**, **SQLAlchemy**, and **PostgreSQL**.

---

## Overview

Managing schedules across multiple client brands and specialized operational processes (Customer Support, Abandoned Cart Conversions, Retention, Non-Delivery Reports, Order Escalations) introduces several operational challenges:

- **Mixed Staffing Topologies**: Some client accounts are managed end-to-end by a single dedicated specialist, while high-volume accounts rely on multi-person teams sharing or splitting processes.
- **Decoupled Calendars**: Brand and process operating schedules (`365_DAYS`, `DAILY_EXCEPT_HOLIDAYS`, `SUNDAYS_AND_HOLIDAYS_OFF`, plus day-of-week overrides) operate independently of individual employee weekly offs and leaves.
- **Mid-Month Disruptions**: Approved leaves, compensatory offs, and working-rule updates require scoped revalidation and partial regeneration without disturbing unaffected schedules.

SmartRoster solves this at the data-model and scheduling-engine level rather than acting as a static calendar UI.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 6, Tailwind CSS 4, React Router, Axios, Lucide React, Recharts |
| **Backend** | Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0 ORM, Alembic |
| **Database** | PostgreSQL (production) / SQLite (local fallback) |
| **Scheduling Engine** | Deterministic constraint-based Python engine (scarcity-first MRV ordering, hard/soft constraint separation) |
| **Security & Auth** | JWT (`python-jose`), `bcrypt` password hashing, Role-Based Access Control (`ADMIN`, `OPERATIONS_MANAGER`, `POD_LEAD`) |
| **Exports & Testing** | `openpyxl` (`.xlsx`), `csv`, `pytest` + FastAPI `TestClient` |

---

## Key Features

- **Operational Dashboard**: Live database-computed KPIs, 6 interactive Recharts visualizations, daily staffing snapshots, upcoming leaves, critical conflicts, and quick actions.
- **Organization & Resource Management**: Full CRUD with search, filtering, sorting, and pagination for Employees (including detail profiles), Brands, Processes, Operational Pods & Pod Leads, and dynamic Employee-to-Brand/Process Allocations.
- **Client Working Rules & Availability**: Support for `365_DAYS`, `DAILY_EXCEPT_HOLIDAYS`, and `SUNDAYS_AND_HOLIDAYS_OFF` calendars per brand/process, day-of-week minimum staffing overrides, special operating days, company-wide/brand-specific holidays, planned/approved/pending leaves, compensatory offs, and single-day availability overrides.
- **Monthly Roster Generation & Plan Comparison**: Generate monthly drafts for the whole company or a specific pod/brand subset, preview coverage before saving, and compare `BALANCED` (fairness & rotation) vs `PREFERENCE_FIRST` strategies side-by-side.
- **Five Roster Views**: Company-wise, Pod-wise, Brand-wise, Process-wise, and Employee-wise Calendar views with Matrix and Table modes.
- **Conflict Detection & Resolution**: Automatically flags 9 conflict types (`NO_AVAILABLE_EMPLOYEE`, `ASSIGNED_ON_LEAVE`, `ASSIGNED_ON_WEEKLY_OFF`, `INSUFFICIENT_STAFFING`, `OVERLAPPING_ASSIGNMENT`, `UNASSIGNED_PROCESS_REQUIREMENT`, `MULTI_BRAND_UNAVAILABILITY`, `WORKING_RULE_VIOLATION`, `PREFERENCE_VIOLATION`), distinguishes mandatory constraints from soft preference alerts, and suggests eligible backup employees.
- **Manual Editing, Partial Regeneration & Approvals**: Dry-run impact validation before saving manual overrides, scoped partial regeneration preserving unaffected dates, full `RosterHistory` audit trail, in-app notifications, Pod Lead review sign-off, and CSV / `.xlsx` exports.

---

## Project Structure

```text
Smart-Roaster-Management-System/
├── backend/
│   ├── app/
│   │   ├── core/          # Settings, JWT + bcrypt security, RBAC dependencies
│   │   ├── database/      # SQLAlchemy engine, session factory, declarative Base
│   │   ├── models/        # 18 normalized relational ORM models
│   │   ├── schemas/       # Pydantic v2 request/response schemas
│   │   ├── services/      # scheduler.py, conflict_detector.py, change_manager.py, report_exporter.py
│   │   ├── routers/       # 16 modular FastAPI REST routers (/api/*)
│   │   └── main.py        # FastAPI entrypoint, CORS, lifespan setup
│   ├── migrations/        # Alembic migration environment and versions
│   ├── tests/             # pytest integration and constraint tests
│   ├── seed.py            # Idempotent sample dataset generator (34 staff, 10 brands, 4 pods)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/    # Accessible <dialog> modals, sortable DataTable, StatCard, Badge
│   │   ├── context/       # AuthContext, ToastContext
│   │   ├── layouts/       # Collapsible sidebar + top navigation layout
│   │   ├── pages/         # Dashboard, CRUD modules, Monthly Roster, Conflicts, Reports, Settings
│   │   └── services/      # Axios API client with auth interceptors
│   ├── vercel.json
│   └── package.json
├── docker-compose.yml     # Local PostgreSQL 16 service
├── render.yaml            # Render deployment blueprint (API + PostgreSQL)
├── .env.example
└── README.md
```

---

## Architecture & Scheduling Engine

### Database Model
The relational schema normalizes entities across 18 tables without comma-separated reference strings:
- **Core Org**: `users`, `notifications`, `pods`, `employees`, `employee_preferences`
- **Operations & Rules**: `brands`, `processes`, `brand_processes`, `employee_assignments`, `working_rules`, `special_operating_days`, `employee_availability`, `leaves`, `holidays`, `holiday_brands`
- **Scheduling & Governance**: `rosters`, `roster_assignments`, `scheduling_conflicts`, `roster_history`, `roster_approvals`

### How Scheduling & Validation Work
1. **Calendar Evaluation**: For each date in the month, `evaluate_brand_process_demand()` checks `SpecialOperatingDay` overrides, `WorkingRule` day-of-week staffing, and `Holiday` scopes (company-wide or brand-specific) to compute required headcount per `(brand, process)`.
2. **Availability Filtering**: `evaluate_employee_day_status()` independently checks approved leaves/comp-offs, explicit availability overrides, and scheduled weekly offs.
3. **Scarcity-First Allocation**: Daily demands are sorted by Minimum Remaining Values (fewest eligible available employees first) so single-resource accounts are scheduled before flexible multi-resource pools.
4. **Hard vs. Soft Separation**: Mandatory constraints (never scheduling on approved leave, weekly off, or ineligible processes) are never broken. If staffing is insufficient, the engine produces a valid partial roster and logs structured `SchedulingConflict` entries with suggested replacements.
5. **Revalidation & Partial Regeneration**: `validate_roster()` audits saved rosters across all 9 constraint rules, while `partial_regenerate_roster()` re-solves only targeted date ranges/brands/employees and preserves all other entries.

---

## Local Development Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL 15+ (optional locally — SQLite is used by default if `DATABASE_URL` is not overridden, or run `docker compose up -d` for Postgres)

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Create `backend/.env` from `.env.example`:
```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres_password@localhost:5432/smart_roster
# Or SQLite for quick local runs:
# DATABASE_URL=sqlite:///./smart_roster.db
SECRET_KEY=change-this-in-production
CORS_ORIGINS=http://localhost:5173
```

Run migrations, seed sample data, and start the API server:
```bash
python -m alembic upgrade head
python seed.py
python -m uvicorn app.main:app --reload --port 8000
```
Interactive API docs are available at `http://localhost:8000/docs`.

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Demo Accounts (Seed Data)

| Role | Email | Password |
|---|---|---|
| Admin | `admin@datastraw.in` | `Admin@123` |
| Operations Manager | `ops@datastraw.in` | `Ops@123` |
| Pod Lead (Alpha Pod) | `podlead.alpha@datastraw.in` | `Lead@123` |
| Pod Lead (Bravo Pod) | `podlead.bravo@datastraw.in` | `Lead@123` |

---

## Running Tests

```bash
cd backend
python -m pytest -v
```

The test suite (`backend/tests/test_smart_roster.py`) covers RBAC permissions, CRUD & duplicate validation, leaves/comp-offs/holidays, 30+ employee monthly generation, hard constraint enforcement, manual edit impact previews, partial regeneration, plan comparison, approval workflow, and CSV/Excel exports.

---

## Deployment

### Backend & PostgreSQL (Render)
1. Create a new **Blueprint** on Render connected to this repository (`render.yaml` provisions a managed PostgreSQL database and the FastAPI web service).
2. Set `CORS_ORIGINS` to your deployed frontend origin.

### Frontend (Vercel)
1. Import the repository into Vercel with **Root Directory** set to `frontend`.
2. Add the environment variable `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api`.
3. Deploy (`frontend/vercel.json` handles client-side SPA routing).
