# Schedulix — System Architecture

## 1. Overview

Schedulix is an Intelligent Academic Timetable & Room Conflict Resolution Engine built with a strict separation between presentation (React/TypeScript) and authoritative constraint optimization (Python/FastAPI + Google OR-Tools CP-SAT).

## 2. High-Level Architecture

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, React Router, React Hook Form + Zod, Axios, Recharts, Lucide icons.
  - Never executes authoritative scheduling logic.
  - Communicates exclusively with FastAPI REST endpoints under `/api`.
  - Uses optimistic UI only with full backend validation and rollback on rejection.
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Google OR-Tools CP-SAT, ReportLab.
  - Layered architecture: `api/` (routers) -> `services/` (orchestration & domain rules) -> `repositories/` (data access) -> `models/` (ORM) + specialized engines (`scheduling/`, `conflict_resolution/`, `optimization/`, `exports/`).
- **Database**: SQLite (`schedulix.db`) by default with `PRAGMA foreign_keys=ON`, managed via Alembic migrations (`render_as_batch=True`), configurable via `DATABASE_URL` for PostgreSQL.

## 3. Core Engines

1. **CP-SAT Scheduling Engine (`app/scheduling/`)**:
   - Generates discrete teaching session requirements from batches, subjects, and lecture/lab hours.
   - Filters eligible faculty (qualification + availability + workload) and compatible rooms (type + capacity + equipment + operational status + availability).
   - Builds an OR-Tools CP-SAT model enforcing all 17 hard constraints and optimizing weighted soft objectives.
   - Runs an independent post-solve validator before any timetable can be marked `VALIDATED` or `PUBLISHED`.
2. **Dynamic Conflict Resolution Engine (`app/conflict_resolution/`)**:
   - Handles faculty unavailability and room outages without regenerating the entire timetable.
   - Performs ripple-effect validation against the full schedule and ranks valid proposals using a weighted disruption score.
3. **Soft-Constraint Optimizer (`app/optimization/`)**:
   - Improves quality metrics (student idle gaps, faculty consecutive fatigue, workload balance, room changes, weekly spread) on existing valid schedules while strictly preserving all hard constraints.
4. **Export Engine (`app/exports/`)**:
   - ReportLab PDF generation (batch, faculty, room, department) and RFC 5545 ICS calendar export.
