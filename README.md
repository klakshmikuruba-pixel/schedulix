# Schedulix — Intelligent Academic Timetable & Room Conflict Resolution Engine

**HackIgnite 1.0 — PS03**

Schedulix is a full-stack academic scheduling and dynamic conflict resolution platform powered by **Google OR-Tools CP-SAT**, **FastAPI**, **SQLAlchemy / SQLite**, and **React + TypeScript**. Every scheduling decision, constraint check, manual edit validation, conflict recovery proposal, and quality optimization is executed authoritatively on the Python backend.

---

## Key Features

- **Institutional Resource Management**: Full searchable/filterable CRUD for Departments, Academic Years, Semesters, Student Batches, Subjects, Faculty (with qualifications & availability windows), Classrooms/Laboratories, and Institutional Hours/Breaks/Holidays.
- **CSV Bulk Ingestion & Validation**: Two-step upload preview & confirm workflow with header/type/duplicate/foreign-key checks, downloadable CSV templates, and downloadable row-level error CSVs.
- **Real OR-Tools CP-SAT Scheduling Engine**: Factored `OptionalFixedSizeIntervalVar` + `AddNoOverlap` constraint programming model enforcing all 17 hard constraints (no faculty/room/batch double-booking, room capacity, equipment, qualifications, availability, workload caps, consecutive non-break-spanning labs) and optimizing 7 weighted soft objectives.
- **Independent Timetable Validator**: Separate post-solve verifier that independently checks every hard constraint before any schedule can be marked `validated` or `published`.
- **Versioned Timetable Lifecycle**: `draft` -> `validated` -> `published` -> `archived` with immutable `TimetableVersion` snapshots and `AuditLog` history.
- **Multi-View Timetable Explorer & Safe Manual Editing**: Synchronized Batch, Faculty, and Room weekly grids with drag-and-drop + modal editing, backend conflict rejection (`409 Conflict`), and conflict-free alternative suggestions.
- **Dynamic Minimal-Disruption Conflict Resolution**: Handles Faculty Unavailability and Room Outages without regenerating the whole schedule; performs full-timetable ripple validation and ranks proposals by configurable `DisruptionScore`.
- **Soft-Constraint Optimizer**: Improves student idle gaps, faculty consecutive teaching fatigue, workload balance, room changes, and weekly spread while strictly preserving hard constraints.
- **PDF & ICS Exports**: ReportLab landscape PDF generation (Batch, Faculty, Room, Department) and RFC 5545 `.ics` recurring calendar feeds.
- **Real-Data Analytics Dashboard**: Live database metrics and Recharts visualizations.

---

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Google OR-Tools CP-SAT, ReportLab, Pytest, HTTPX
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, React Hook Form, Zod, Recharts, Lucide React, Vitest, React Testing Library
- **Database**: SQLite (`schedulix.db`) by default with `PRAGMA foreign_keys=ON`; extensible via `DATABASE_URL` to PostgreSQL

---

## Architecture & Database Structure

See [docs/architecture.md](docs/architecture.md), [docs/algorithm.md](docs/algorithm.md), [docs/api_documentation.md](docs/api_documentation.md), and [docs/demo_guide.md](docs/demo_guide.md).

19 SQLAlchemy entities: `Department`, `AcademicYear`, `Semester`, `Batch`, `Subject`, `Faculty`, `FacultySubjectQualification`, `FacultyAvailability`, `Room`, `RoomAvailability`, `InstitutionalConfiguration`, `Timetable`, `TimetableSession`, `SchedulingJob`, `ConflictReport`, `UnavailabilityReport`, `ReschedulingRecommendation`, `TimetableVersion`, `AuditLog`.

---

## Windows PowerShell Setup & Startup

### 1. Prerequisites
- Python 3.12+ (`python --version`)
- Node.js 20+ & npm (`node --version`, `npm --version`)

### 2. Backend Installation & Environment
```powershell
cd Schedulix\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Optionally copy `.env.example` to `.env` in `Schedulix\` to customize `DATABASE_URL` or solver time limits.

### 3. Database Initialization & Sample Data Seeding (One Command)
```powershell
cd Schedulix\backend
.\.venv\Scripts\python.exe ..\scripts\seed_database.py
```
This runs `alembic upgrade head` and imports the consistent sample dataset (`sample_data/*.csv`: 3 departments, 9 rooms, 6 batches, 12 subjects, 12 faculty, and availability windows).

### 4. Start Backend Server
```powershell
cd Schedulix
.\scripts\run_backend.ps1
```
Backend runs at `http://localhost:8000` (Swagger docs at `http://localhost:8000/docs`).

### 5. Frontend Installation & Startup (New PowerShell Window)
```powershell
cd Schedulix\frontend
npm.cmd install
npm run dev
```
Or use `.\scripts\run_frontend.ps1`. Frontend runs at `http://localhost:5173`.

---

## Running Automated Tests

### Backend (Pytest)
```powershell
cd Schedulix\backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend (TypeScript Build & Vitest)
```powershell
cd Schedulix\frontend
npm run build
npm test
```

---

## Troubleshooting

- **Windows Application Control / pip.exe blocked**: Use `.\.venv\Scripts\python.exe -m pip ...` instead of `pip.exe`.
- **OR-Tools DLL error on older wheels**: `requirements.txt` pins `ortools==9.15.6755`, which is verified on Windows 11 with Python 3.12.
- **CORS issues**: Ensure `CORS_ORIGINS` includes `http://localhost:5173` and `http://127.0.0.1:5173`.
