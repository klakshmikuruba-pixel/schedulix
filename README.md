# Schedulix — Intelligent Academic Timetable & Room Conflict Resolution Engine

Schedulix is a full-stack academic scheduling, role-based timetable portal, and dynamic conflict resolution platform powered by **Google OR-Tools CP-SAT**, **FastAPI**, **SQLAlchemy / local SQLite**, and **React + TypeScript**. Every scheduling decision, hard-constraint check, manual edit validation, conflict recovery proposal, and request approval is executed authoritatively on the Python backend.
-------------------------------
## Architecture & Role-Based Portals

Schedulix provides a public landing experience and three role-based portals connected to the same FastAPI backend and persistent local SQLite database:

1. **Public Landing & Role Selection (`/`, `/get-started`)**:
   - Introduces Schedulix's automated CP-SAT timetable generation and conflict resolution without exposing private administrative or faculty data.
   - Guides users to Student, Faculty, or Administrator portals.
2. **Student Portal (`/student`) — Public Read-Only**:
   - No login required.
   - Dynamically fetches Departments, Semesters, and Batches/Sections from SQLite.
   - Displays **only** the latest administrator-published timetable for the selected batch (draft/validated/archived timetables and private faculty data are never exposed).
3. **Faculty Portal (`/faculty/login`, `/faculty/dashboard`) — Authenticated**:
   - Secure PBKDF2-HMAC-SHA256 password authentication and signed Bearer JWT session.
   - **My Timetable**: Weekly grid showing only classes assigned to the authenticated faculty member.
   - **Dashboard Summaries**: Today's classes, upcoming classes, weekly teaching hours, and request counts.
   - **Request Leave / Unavailability** & **Request Timetable Change**: Submit requests with optional preferred alternatives (never auto-modifies the timetable).
   - **My Requests**: Track pending, approved, rejected, or resolved status alongside administrator remarks and decision timestamps.
4. **Administrator Portal (`/admin/login`, `/admin/dashboard`) — Authenticated**:
   - Full CRUD for Departments, Batches, Subjects, Faculty (with qualifications, availability, and login account provisioning), Classrooms & Labs, and Institutional Settings.
   - CSV Bulk Import with two-step validation preview, row-level error CSV download, and SQLite persistence.
   - **CP-SAT Timetable Generator**: Hard-constraint solver with `OPTIMAL`/`FEASIBLE`/`INFEASIBLE`/`UNKNOWN`/`MODEL_INVALID` handling and independent post-solve validation.
   - **Timetable Explorer**: Synchronized Batch, Faculty, and Room grids with drag-and-drop and modal editing validated by the backend (`409 Conflict` + conflict-free alternatives on clash).
   - **Conflict Assistant**: Faculty unavailability and room outage recovery with ripple validation and minimal-disruption ranking.
   - **Faculty Requests**: Review pending faculty requests, inspect backend-verified conflict-free alternatives, and atomically approve (validating + versioning + auditing) or reject with remarks.
   - **Analytics & Audit Logs**: Real database metrics and audit trail.
   - **PDF Timetable Export**: ReportLab landscape PDFs scoped by Batch, Faculty, Room, or Department.

---

## Project Structure

```text
Schedulix/
├── backend/
│   ├── alembic/                 # Alembic migration environment & versioned migrations
│   ├── app/
│   │   ├── api/                 # FastAPI routers (auth, student, faculty_portal, admin_requests, CRUD, scheduling, etc.)
│   │   ├── conflict_resolution/ # Dynamic minimal-disruption conflict resolution engine
│   │   ├── core/                # Config, PBKDF2/JWT security, RBAC auth dependencies, exceptions, logging
│   │   ├── database/            # SQLAlchemy engine, PRAGMA foreign_keys=ON, SessionLocal, Base
│   │   ├── exports/             # ReportLab PDF timetable generator
│   │   ├── models/              # 21 SQLAlchemy ORM models (including User & FacultyRequest)
│   │   ├── scheduling/          # Slot builder, requirement generator, OR-Tools CP-SAT solver, independent validator
│   │   ├── schemas/             # Pydantic v2 request/response schemas
│   │   ├── services/            # Scheduling, timetable editing, CSV import, audit services
│   │   └── utils/               # Time & day normalization helpers
│   ├── data/                    # Persistent local SQLite directory (gitignored) -> schedulix.db
│   ├── tests/                   # Pytest integration, persistence, RBAC, and E2E suites
│   ├── alembic.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/          # Modal, ConfirmDialog, StatusBadge, RequireRole, StateFeedback
│   │   ├── contexts/            # AuthContext, ToastContext
│   │   ├── layouts/             # Admin AppLayout with role-aware navigation & sign-out
│   │   ├── pages/               # Landing, GetStarted, StudentPortal, Login, FacultyDashboard, Admin pages
│   │   ├── services/            # Axios API client with Bearer token interceptor & blob downloads
│   │   └── types/               # TypeScript interfaces
│   └── package.json
├── sample_data/                 # Consistent institutional sample CSVs
├── scripts/
│   ├── backup_database.py       # Safe online SQLite backup tool
│   ├── create_admin.py          # CLI script to provision/reset administrator login credentials
│   ├── import_sample_data.py    # Imports sample_data/*.csv through CSV validation service
│   ├── run_backend.ps1
│   ├── run_frontend.ps1
│   └── seed_database.py         # Runs Alembic migrations + imports sample dataset
└── docs/                        # Architecture, algorithm, API, and demo guides
```

---

## Local SQLite Database & Persistence

- **Database Location**: `backend/data/schedulix.db` (resolved to an absolute path from `backend/app/core/config.py`, independent of current working directory).
- **Foreign Keys & Integrity**: SQLite enforces `PRAGMA foreign_keys=ON` and `PRAGMA busy_timeout=5000` on every connection.
- **Gitignore**: `backend/data/` is listed in `.gitignore` so local institutional records and user credentials are never committed.
- **Safe Backup**: Run `.\backend\.venv\Scripts\python.exe scripts\backup_database.py` to create a consistent SQLite hot backup in `backend/data/backups/`.
- **Portability**: To move the application to another laptop, copy the project folder along with `backend/data/schedulix.db`, install Python/Node dependencies, and run `alembic upgrade head`.

---

## Setup & Startup (Windows PowerShell)

### 1. Backend Installation
```powershell
cd Schedulix\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Database Initialization & Sample Data Seeding
Run Alembic migrations (and optionally import the sample CSV dataset):
```powershell
cd Schedulix\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
# Optional: seed sample departments, rooms, batches, subjects, faculty & availability
.\.venv\Scripts\python.exe ..\scripts\seed_database.py
```

### 3. Initial Administrator Account Setup
No production administrator password is hardcoded in the source code. Create your initial administrator account with:
```powershell
cd Schedulix
.\backend\.venv\Scripts\python.exe scripts\create_admin.py --email admin@schedulix.edu --name "System Administrator"
```
You will be prompted securely for the password (or pass `--password` / `SCHEDULIX_ADMIN_PASSWORD`).

### 4. Faculty Account Creation & Login
After creating or importing faculty records, an administrator can provision login credentials for any faculty member from **Administrator Portal -> Faculty -> Manage Login (key icon)** or via `POST /api/faculty/{faculty_id}/account`. Faculty members sign in at `/faculty/login` using their institutional faculty email and password.

### 5. Start Backend & Frontend
Backend (`http://localhost:8000`, Swagger at `http://localhost:8000/docs`):
```powershell
cd Schedulix
.\scripts\run_backend.ps1
```
Frontend (`http://localhost:5173`):
```powershell
cd Schedulix\frontend
npm.cmd install
npm run dev
```

---

## Core Workflows

- **Student Timetable Access**: Visit `/student` (or click **Get Started -> Student Portal**). Choose Department, Semester, and Batch/Section, then click **Go** to view the latest published timetable.
- **CSV Import**: In Administrator Portal -> **Data Import**, select an entity type (`departments`, `rooms`, `batches`, `subjects`, `faculty`, `faculty_availability`), upload a CSV to preview row-level validation/duplicates/FK checks, download any error CSV, and click **Confirm Import** to persist valid rows to SQLite.
- **CP-SAT Generation & Hard-Constraint Validation**: **Timetable Generator** builds discrete slots (respecting lunch/breaks/holidays), models all hard constraints in OR-Tools CP-SAT, and runs `validate_timetable_independently()` before allowing `validated` or `published` status transitions.
- **Faculty Request Approval Workflow**: Faculty submit leave/unavailability or timetable change requests from `/faculty/dashboard`. Administrators review requests in **Faculty Requests**, inspect backend-verified conflict-free alternatives, and either atomically approve (validating hard constraints, updating the session, incrementing timetable version, and recording an audit log) or reject with remarks.
- **PDF Export**: In **Export Center**, choose the timetable version, select scope (`batch`, `faculty`, `room`, or `department`) and optional entity filter, and click **Download PDF Schedule**.

---

## Features Intentionally Removed & Known Limitations

- **Removed — ICS Calendar Export**: All RFC 5545 `.ics` routes, services, UI cards, and tests were removed. Export Center now provides **PDF Timetable Export** only.
- **Removed — Separate Soft-Constraint Optimization**: The standalone Optimization page, `/api/optimization/*` endpoints, soft-preference weights UI, and 20-second optimization budget were removed. CP-SAT timetable generation and independent hard-constraint validation remain fully intact.
- **Known Limitation**: Because the separate soft-constraint optimization feature and soft-objective minimization were removed, any generated timetable is guaranteed to satisfy all hard constraints (zero clashes, valid rooms, capacities, qualifications, and availability), **but may not be the most balanced or convenient timetable** with respect to student idle gaps, consecutive faculty fatigue, or daily subject spread.

---

## Automated Verification Results

- **Backend (`cd backend; .\.venv\Scripts\python.exe -m pytest -v`)**: **11 passed** (`test_conflicts_and_exports.py`, `test_crud.py`, `test_csv_import.py`, `test_health.py`, `test_portals_and_e2e.py`, `test_scheduling.py`, `test_timetable_edits.py`).
- **Frontend TypeScript + Vite Build (`cd frontend; npm run build`)**: **Succeeded** (`tsc -b && vite build`).
- **Frontend Tests (`cd frontend; npm test`)**: **5 passed** (`src/__tests__/App.test.tsx`).
