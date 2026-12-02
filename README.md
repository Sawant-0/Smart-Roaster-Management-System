# Smart Roster Management System

**DataStraw Tech Internship Assessment — Complete Full-Stack Operations Scheduling Platform**

---

## 1. Project Overview

The **Smart Roster Management System** is an enterprise-grade, full-stack web application built for D2C operations teams managing 30+ employees across multiple brands, operational processes, and pods. Unlike static calendar UIs, it implements a **deterministic constraint-based scheduling engine**, **real-time conflict detection**, **manual edit impact validation**, **partial schedule regeneration**, **alternative plan comparison**, and a **multi-role approval workflow**.

---

## 2. Problem Statement

Operations agencies managing multiple D2C brands face complex monthly rostering challenges:
- **Non-uniform staffing**: ~80% of brands have a single dedicated employee handling all processes, while ~20% have 2–3 employees splitting or sharing processes.
- **Independent calendars**: Brand/process operating calendars (`365_DAYS`, `DAILY_EXCEPT_HOLIDAYS`, `SUNDAYS_AND_HOLIDAYS_OFF`) are decoupled from individual employee weekly-off schedules.
- **Dynamic changes**: Approved leaves, compensatory offs, single-day unavailability overrides, and mid-month rule changes can leave single-resource or multi-brand accounts uncovered unless detected and revalidated immediately.

---

## 3. Technology Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18, Vite 6, Tailwind CSS 4, React Router, Axios, Lucide React, Recharts |
| **Backend** | Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0 ORM, Alembic |
| **Database** | PostgreSQL (production) / SQLite (zero-setup local fallback) |
| **Scheduling Engine** | Deterministic Constraint-Based Python Scheduler (MRV scarcity ordering + hard/soft constraint separation) |
| **Auth & Security** | JWT (`python-jose`), `bcrypt` password hashing, Role-Based Access Control (`ADMIN`, `OPERATIONS_MANAGER`, `POD_LEAD`) |
| **Exports & Testing** | `openpyxl` (`.xlsx`), Python `csv`, `pytest` + FastAPI `TestClient` |
| **Deployment** | Vercel (Frontend), Render (Backend), Managed PostgreSQL |

---

## 4. Key Features

- **Operational Dashboard**: 11 live DB-computed KPIs, 6 Recharts visualizations, today's roster snapshot, upcoming leaves, critical conflicts, pending approvals, and quick actions.
- **Full CRUD & Search/Pagination**: Employees (with personal/pod/brand/leave/roster detail page), Brands, Processes, Operational Pods & Pod Leads, Dynamic Resource Allocations, Working Rules & Special Operating Days, Leave & Comp-Off Management, and Company/Brand Holidays.
- **Deterministic Monthly Roster Generation**: Enforces mandatory availability/leave/weekly-off/calendar constraints first, then optimizes soft preferences and workload fairness.
- **5 Roster Views**: Company-wise, Pod-wise, Brand-wise, Process-wise, and Employee-wise Calendar + Table/Matrix views.
- **Conflict Detection & 1-Click Resolution**: Detects 9 conflict types (`NO_AVAILABLE_EMPLOYEE`, `ASSIGNED_ON_LEAVE`, `ASSIGNED_ON_WEEKLY_OFF`, `INSUFFICIENT_STAFFING`, `OVERLAPPING_ASSIGNMENT`, `UNASSIGNED_PROCESS_REQUIREMENT`, `MULTI_BRAND_UNAVAILABILITY`, `WORKING_RULE_VIOLATION`, `PREFERENCE_VIOLATION`) and suggests eligible backup employees.
- **Manual Roster Editing & Partial Regeneration**: Dry-run impact preview before saving manual edits, full `RosterHistory` audit log, and scoped partial regeneration that preserves unaffected roster entries.
- **Alternative Plan Comparison & Approval Workflow**: Compare `BALANCED` vs `PREFERENCE_FIRST` plans side-by-side; Draft → Pending Review (Pod Lead sign-off) → Approved → Published.
- **Reporting**: CSV roster, CSV conflict report, and multi-sheet Excel (`.xlsx`) workbook exports.

---

## 5. Architecture

```text
smart-roster-management/
├── backend/
│   ├── app/
│   │   ├── core/          # Config, JWT + bcrypt security, RBAC dependencies
│   │   ├── database/      # SQLAlchemy engine, session, declarative Base
│   │   ├── models/        # 18+ normalized relational ORM tables
│   │   ├── schemas/       # Pydantic v2 validation schemas
│   │   ├── services/      # scheduler.py, conflict_detector.py, change_manager.py, report_exporter.py
│   │   ├── routers/       # 16 modular FastAPI REST routers (/api/*)
│   │   └── main.py        # FastAPI entrypoint, CORS, lifespan
│   ├── migrations/        # Alembic migrations
│   ├── tests/             # pytest suite covering CRUD, constraints, & Scenarios 1–3
│   ├── seed.py            # Realistic 34-employee / 10-brand / 4-pod seed script
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/    # Accessible <dialog> Modals, Sortable DataTable, Badge, StatCard
│   │   ├── context/       # AuthContext, ToastContext
│   │   ├── layouts/       # Collapsible sidebar + topbar AppLayout
│   │   ├── pages/         # 14 complete pages (Dashboard through Settings)
│   │   └── services/      # Axios client with JWT interceptors
│   ├── vercel.json
│   └── package.json
├── docker-compose.yml     # Local PostgreSQL 16 container
├── render.yaml            # Render backend + PostgreSQL blueprint
├── .env.example
└── README.md
```

---

## 6. Database Design

The relational schema consists of **18 normalized tables** (no comma-separated foreign lists):
- `users`, `notifications`
- `pods`, `employees`, `employee_preferences`
- `brands`, `processes`, `brand_processes`, `employee_assignments`
- `working_rules`, `special_operating_days`, `employee_availability`, `leaves`, `holidays`, `holiday_brands` (M2M)
- `rosters`, `roster_assignments`, `scheduling_conflicts`, `roster_history`, `roster_approvals`

---

## 7. Scheduling Algorithm

1. **Context Loading**: Loads active employees, pod memberships, active `BrandProcess` demands, `WorkingRule`s, `SpecialOperatingDay`s, `Holiday`s, `EmployeeAssignment`s, `Leave`s, and `EmployeeAvailability` overrides.
2. **Calendar vs. Employee Decoupling**: For every date `d` and `(brand, process)`, determines whether the process operates (`365_DAYS`, `DAILY_EXCEPT_HOLIDAYS`, or `SUNDAYS_AND_HOLIDAYS_OFF`) and its required `min_staff` (including day-of-week overrides). Independently evaluates each employee's availability (`APPROVED` leave/comp-off, explicit override, `weekly_off_day`).
3. **Scarcity-First (MRV) Allocation**: Sorts daily `(brand, process)` requirements by fewest available eligible employees so single-resource brands are allocated before flexible multi-resource pools.
4. **Hard vs. Soft Separation**: Mandatory constraints (never assign on approved leave, weekly off, or ineligible process) are never violated. Soft preferences (`preferred_working_days`, `avoid_holiday_work`, `max_consecutive_work_days`, fair Sunday rotation) determine candidate ranking (`BALANCED` vs `PREFERENCE_FIRST`).
5. **Explainable Partial Rosters**: If a requirement cannot be filled, the engine never silently drops it—it generates a valid partial roster and records a structured `SchedulingConflict` with root-cause explanation and suggested backup employee.

---

## 8. Conflict Detection

`conflict_detector.py` validates any saved roster across 9 distinct rules, classifying each issue as **Mandatory (`is_mandatory=True`)** vs **Preference Alert (`is_mandatory=False`)** and Severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), while identifying eligible replacement candidates from the same brand or cross-trained process pool.

---

## 9. Installation & Local Development

### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL 15+ (or Docker via `docker compose up -d`, or SQLite fallback configured by default in `.env.example`)

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

### Environment Configuration (`.env`)
Copy `.env.example` to `backend/.env`:
```env
DATABASE_URL=postgresql+psycopg2://postgres:postgres_password@localhost:5432/smart_roster
# Or for zero-setup local SQLite:
# DATABASE_URL=sqlite:///./smart_roster.db
SECRET_KEY=your-secret-key
CORS_ORIGINS=http://localhost:5173
```

### Database Migration & Sample Data
```bash
cd backend
python -m alembic upgrade head
python seed.py
```

### Run Backend Server
```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000
```
Interactive Swagger API Docs: `http://localhost:8000/docs`

### Frontend Setup & Run
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`

---

## 10. Testing Instructions

```bash
cd backend
python -m pytest -v
```
Tests verify RBAC, Employee/Brand/Process/Pod/Assignment CRUD, duplicate prevention, leaves/comp-offs/holidays, 30+ employee monthly generation, mandatory constraint enforcement, manual edit validation, Scenarios 1–3, partial regeneration, plan comparison, approval workflow, and CSV/Excel exports.

---

## 11. Deployment Instructions (Vercel + Render + PostgreSQL)

1. **Database & Backend (Render)**:
   - Push this repository to GitHub.
   - In Render, create a **Blueprint** from `render.yaml` (provisions PostgreSQL + FastAPI web service).
   - Set `CORS_ORIGINS` to your Vercel frontend URL (e.g., `https://smart-roster.vercel.app`).
2. **Frontend (Vercel)**:
   - Import the repo in Vercel with **Root Directory** = `frontend`.
   - Set Environment Variable `VITE_API_BASE_URL=https://<your-render-backend>.onrender.com/api`.
   - Deploy (`vercel.json` handles SPA client-side routing).

---

## 12. Demo Credentials

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@datastraw.in` | `Admin@123` |
| **Operations Manager** | `ops@datastraw.in` | `Ops@123` |
| **Pod Lead (Alpha Pod)** | `podlead.alpha@datastraw.in` | `Lead@123` |
| **Pod Lead (Bravo Pod)** | `podlead.bravo@datastraw.in` | `Lead@123` |

---

## 13. Assessment Questions & Engineering Answers

### 1. How did you model employees, brands, processes, pods, and their relationships?
I modeled them using normalized relational tables in SQLAlchemy/PostgreSQL with zero comma-separated reference strings:
- `Pod` (1) → (N) `Employee`, with a designated `pod_lead_id` foreign key pointing back to `Employee`.
- `Brand` (M) ↔ (N) `Process` via the `BrandProcess` junction table, which stores process-level `calendar_type` and `min_staff_required` so different processes within the same brand can have independent operating rules.
- `EmployeeAssignment` links `(employee_id, brand_id, process_id)` with `assignment_role` (`PRIMARY`, `SECONDARY`, `BACKUP`), `workload_percentage`, `start_date`, `end_date`, and `status`. This cleanly supports 1-to-1 single-resource accounts, 1-to-many multi-brand specialists, and many-to-many shared processes.

### 2. How does your system generate a roster and determine whether it satisfies the required constraints?
`simulate_roster()` iterates chronologically across every date in the target month. For each date, it evaluates every active `BrandProcess` operating calendar (`365_DAYS`, `DAILY_EXCEPT_HOLIDAYS`, `SUNDAYS_AND_HOLIDAYS_OFF`, plus `SpecialOperatingDay` and day-of-week overrides) to compute daily demand, then sorts demands using a **Minimum Remaining Values (scarcity-first)** heuristic. Eligible assigned employees are filtered against **mandatory hard blocks** (`APPROVED` leaves/comp-offs, explicit `UNAVAILABLE` overrides, scheduled `weekly_off_day`, and `max_brands_per_day`) and ranked by strategy (`BALANCED` vs `PREFERENCE_FIRST`). Afterward, `validate_roster()` verifies all 9 constraint rules and computes `coverage_percentage` and `mandatory_conflicts_count`. A roster is valid (`is_valid=True`) only when `mandatory_conflicts_count == 0`.

### 3. How did you handle the difference between single-resource brands and brands with multiple employees?
Both use the same unified `BrandProcess` + `EmployeeAssignment` data model rather than special-cased branches. In `seed.py`, 8 of 10 brands (80%) have a single `PRIMARY` employee covering all processes of that brand (with optional `BACKUP` assignments for overflow), while 2 brands (`LuxeGlow Beauty` and `NovaTech Audio`) have 3 employees splitting or sharing processes (`CS` with `min_staff_required=2`). During scheduling, MRV scarcity ordering automatically prioritizes single-resource brands first because they have the fewest eligible candidates, while multi-employee pools balance shifts and Sunday coverage fairly.

### 4. What happens when an employee manages all processes for a brand but is unavailable on a required working day?
When a single-resource employee is unavailable (weekly off, approved leave, comp-off, or availability override) on an operating day:
1. The engine **never** forces the unavailable employee onto the shift.
2. It searches `find_backup_candidate()` for an available `BACKUP`/cross-trained employee in the same process pool.
3. If an eligible backup exists (as in `AuraSkin Botanicals`), coverage is maintained or recommended for 1-click assignment.
4. If no eligible backup exists (as in `Kinetix Fuel` when `Priya Nair` is on approved leave or Tuesday weekly off), the system generates a valid partial roster, flags a `CRITICAL` `NO_AVAILABLE_EMPLOYEE` conflict explaining the exact root cause and affected processes, and surfaces the unresolved coverage gap to the Operations Manager.

### 5. How does your system handle conflicting requirements or insufficient staffing?
The engine strictly distinguishes **Mandatory Constraints** (`is_mandatory=True`: approved leave, weekly off, minimum coverage shortfall, ineligible assignment, overlapping capacity) from **Soft Preferences** (`is_mandatory=False`: consecutive day limits, preferred working days, pending leave warnings). Mandatory constraints are never overridden to satisfy preferences. When staffing is insufficient, the roster is still generated for all satisfiable slots, while every shortfall produces an actionable `SchedulingConflict` record with severity (`CRITICAL`/`HIGH`), explanation, and suggested replacement. The approval workflow blocks standard approval while `mandatory_conflicts_count > 0`.

### 6. Which parts of the process did you automate, and which did you leave under human control? Why?
- **Automated**: Calendar evaluation, availability aggregation, scarcity-ordered monthly assignment generation, 9-rule conflict detection, backup candidate ranking, partial regeneration of impacted slots, and audit logging. Deterministic computation eliminates manual spreadsheet errors across 30+ employees × 31 days.
- **Human Control**: Leave approvals/rejections, manual roster overrides (with automated pre-save impact warnings), resolving or acknowledging critical coverage gaps, Pod Lead review sign-off, and final roster publication. Human judgment is essential for client-facing trade-offs (e.g., whether to approve overtime, cross-train a backup, or notify a client brand).

### 7. If the company doubled its team and brand count, what would you change about your solution?
At 60–100+ employees and 20+ brands:
1. Replace the greedy heuristic with **Google OR-Tools CP-SAT** inside `scheduler.py` to guarantee globally optimal fairness and minimal Sunday/holiday burden across larger multi-brand constraint graphs.
2. Offload full-month generation and `.xlsx` export to an async task worker (Celery/Redis or FastAPI background queue) so HTTP requests remain non-blocking.
3. Add composite PostgreSQL indexes / table partitioning on `roster_assignments(roster_id, roster_date)` and paginate matrix views by Pod on the frontend.

### 8. If you had one additional week to work on this, what would you improve first?
1. **OR-Tools CP-SAT Optimizer** with configurable constraint weights and shift-swap suggestions.
2. **Interactive Drag-and-Drop Calendar Matrix** with real-time WebSocket updates when Pod Leads submit reviews or leaves are approved.
3. **Automated Email/Slack Webhook Alerts** when a published roster incurs a new coverage gap due to emergency unplanned leave.

---

## 14. Submission Email Template

**To:** `ozair.shaikh@datastraw.in`, `aryan.jaiswal@datastraw.in`  
**CC:** `talent@datastraw`  
**Subject:** `Smart Roster Management System Assignment - [Your Full Name]`

```text
Hi Ozair and Aryan,

Please find my submission for the DataStraw Tech Internship Assignment (Smart Roster Management System):

- Application URL: [YOUR_DEPLOYED_VERCEL_URL]
- GitHub Repository: [YOUR_GITHUB_REPOSITORY_URL]
- LinkedIn Profile: [YOUR_LINKEDIN_PROFILE_URL]

Approach Note:
I modeled employees, pods, brands, processes, and client-specific working calendars in a normalized relational PostgreSQL/SQLAlchemy schema that decouples brand operating rules from individual employee weekly offs and leaves. A deterministic scarcity-first Python scheduling engine enforces mandatory availability and coverage constraints prior to soft preferences, while a dedicated conflict detector and partial regeneration service handle mid-month unavailability changes without disturbing unaffected schedules.

Best regards,
[Your Full Name]
```
