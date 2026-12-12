# Schedulix — Development Progress Tracker

**Workspace:** `C:\Users\acer\.gemini\antigravity\scratch\Schedulix`  
**Status:** Complete — Three-Portal Role-Based Enhancement, Persistent SQLite, Request Workflow & Feature Removals Verified

## Completed Enhancement Phases

- [x] **Persistent Local SQLite Storage**: Configured absolute path resolution to `backend/data/schedulix.db` with `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`, `.gitignore` protection, existing data preserved, and `scripts/backup_database.py`.
- [x] **Removed ICS Calendar Export & Soft-Constraint Optimization**: Removed `app/exports/ics_export.py`, `/api/export/.../ics`, `app/optimization/`, `/api/optimization/*`, `OptimizationPage.tsx`, 20-second optimization budget, and soft-preference weights UI while retaining CP-SAT generation, hard-constraint validation, Conflict Assistant, and ReportLab PDF export.
- [x] **Authentication & Database Migrations**: Added `User` and `FacultyRequest` models with Alembic migration `98d72a739a70_add_users_and_faculty_requests.py` (preserving existing records), PBKDF2-HMAC-SHA256 hashing, HMAC-SHA256 JWT tokens, RBAC dependencies (`require_admin`, `require_faculty`), and `scripts/create_admin.py`.
- [x] **Public Landing, Role Selection & Student Portal**: Implemented `/` landing page, `/get-started` role selection, and public read-only `/student` portal connected to `/api/student/options` and `/api/student/timetable` (published timetables only).
- [x] **Faculty Portal**: Implemented `/faculty/login` and `/faculty/dashboard` with My Timetable, dashboard summaries, Leave/Unavailability request submission, Timetable Change request submission, and My Requests tracking.
- [x] **Administrator Portal Integration & Faculty Requests**: Protected all `/admin/*` routes and backend APIs, added **Faculty Requests** module (`/admin/faculty-requests`) with constraint checking, feasible alternatives, atomic approval/rejection, versioning, audit logs, and faculty account provisioning in the Faculty Directory.
- [x] **Testing & Documentation**: Verified backend `pytest -v` (11/11 passed), frontend `npm run build`, and frontend `npm test` (5/5 passed). Updated `README.md` and `docs/*.md`.
