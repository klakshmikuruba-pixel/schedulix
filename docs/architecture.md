# Schedulix — System Architecture

## 1. Overview

Schedulix is an Intelligent Academic Timetable & Room Conflict Resolution Engine with three role-based portals (Student, Faculty, Administrator) backed by FastAPI, SQLAlchemy/Alembic, Google OR-Tools CP-SAT, ReportLab, and a persistent local SQLite database.

## 2. High-Level Architecture

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, React Router, React Hook Form + Zod, Axios, Recharts, Lucide icons.
  - Public routes: `/`, `/get-started`, `/student`, `/faculty/login`, `/admin/login`.
  - Role-guarded routes via `RequireRole` + `AuthContext` (`Authorization: Bearer <token>`).
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Google OR-Tools CP-SAT, ReportLab.
  - Role-based access control enforced on backend routers via `require_admin` and `require_faculty` dependencies.
  - Engines: `scheduling/` (slot builder, requirement generator, CP-SAT hard-constraint solver, independent validator), `conflict_resolution/` (dynamic disruption recovery), `exports/` (ReportLab PDF).
- **Database**: Persistent local SQLite stored at `backend/data/schedulix.db` with `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, and Alembic migrations (`render_as_batch=True`).
