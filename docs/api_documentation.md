# Schedulix — REST API Documentation

Interactive OpenAPI / Swagger UI is served at `http://localhost:8000/docs`.

## Public & Authentication Endpoints
- `GET /api/health` — Service and SQLite database connectivity check.
- `POST /api/auth/login` — Authenticate admin or faculty (`expected_role` enforced) and issue Bearer JWT.
- `GET /api/auth/me` — Return authenticated user profile.
- `POST /api/auth/logout` — Record logout audit entry.

## Student Portal (Public, Read-Only)
- `GET /api/student/options` — Dynamically lists active departments, semesters, and batches from SQLite.
- `GET /api/student/timetable?batch_id=...` — Returns **only** the latest `published` timetable for the batch (never exposes draft timetables or private faculty data).

## Faculty Portal (`role=faculty` Required)
- `GET /api/faculty-portal/dashboard` — Authenticated faculty member's published weekly timetable, today/upcoming classes, weekly hours, and request summary.
- `GET /api/faculty-portal/rooms` — Read-only list of active rooms for preferred alternatives.
- `GET /api/faculty-portal/requests` — List requests belonging to the authenticated faculty member.
- `POST /api/faculty-portal/requests` — Submit `leave_unavailability` or `timetable_change` request (ownership of `session_id` verified).

## Administrator Endpoints (`role=admin` Required)
- **Institution & Config**: `GET/PUT /api/configuration`, `/api/academic-years`, `/api/semesters`, `GET /api/audit-logs`
- **Institutional CRUD**: `/api/departments`, `/api/batches`, `/api/subjects`, `/api/faculty`, `/api/rooms`
- **Faculty Login Provisioning**: `GET/POST /api/faculty/{faculty_id}/account`
- **CSV Ingestion**: `GET /api/import/templates`, `GET /api/import/templates/{entity_type}`, `POST /api/import/preview`, `POST /api/import/confirm`
- **Scheduling Engine & Versioning**: `POST /api/scheduling/generate`, `GET /api/scheduling/jobs/{id}`, `GET /api/scheduling/timetables`, `GET /api/scheduling/timetables/{id}`, `POST /api/scheduling/timetables/{id}/validate`, `POST /api/scheduling/timetables/{id}/publish`, `GET /api/scheduling/timetables/{id}/versions`
- **Timetable Explorer & Manual Edits**: `GET /api/timetable/batch/{id}`, `/api/timetable/faculty/{id}`, `/api/timetable/room/{id}`, `PUT /api/timetable/sessions/{id}`, `GET /api/timetable/sessions/{id}/alternatives`
- **Dynamic Conflict Resolution**: `GET /api/conflicts`, `POST /api/conflicts/faculty-unavailability`, `POST /api/conflicts/room-outage`, `POST /api/conflicts/{id}/recommendations`, `POST /api/conflicts/recommendations/{id}/approve`, `POST /api/conflicts/recommendations/{id}/reject`
- **Admin Faculty Requests**: `GET /api/admin/faculty-requests`, `GET /api/admin/faculty-requests/{id}`, `POST /api/admin/faculty-requests/{id}/decide`
- **PDF Export & Analytics**: `GET /api/export/timetable/{id}/pdf?scope=batch|faculty|room|department&entity_id=...`, `GET /api/analytics/overview`, `/api/analytics/faculty-utilization`, `/api/analytics/room-utilization`, `/api/analytics/scheduling-quality`
