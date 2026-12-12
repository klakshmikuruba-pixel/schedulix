# Schedulix — REST API Documentation

Interactive OpenAPI / Swagger UI is automatically served at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Endpoint Groups

### Health & Configuration
- `GET /api/health` — Service and SQLite database connectivity check.
- `GET /api/configuration` — Fetch active institutional working hours, breaks, holidays, and solver/disruption weights.
- `PUT /api/configuration` — Update institutional settings with time-window validation.
- `GET/POST/PUT/DELETE /api/academic-years` & `/api/semesters` — Academic period management.
- `GET /api/audit-logs` — Recent institutional audit trail.

### Institutional CRUD
- `GET, POST, PUT, DELETE /api/departments`
- `GET, POST, PUT, DELETE /api/batches`
- `GET, POST, PUT, DELETE /api/subjects`
- `GET, POST, PUT, DELETE /api/faculty`
- `GET, POST, PUT, DELETE /api/rooms`

All `DELETE` endpoints check foreign-key references and return `409 Conflict` with clear human-readable diagnostics when child records or scheduled sessions exist.

### CSV Ingestion
- `GET /api/import/templates` — List supported CSV schemas.
- `GET /api/import/templates/{entity_type}` — Download CSV template file.
- `POST /api/import/preview` — Multipart CSV upload; validates headers, types, duplicates, and foreign keys; returns `preview_id`, valid/invalid rows, and `error_csv`.
- `POST /api/import/confirm` — Commits validated rows from `preview_id` into SQLite.

### Scheduling Engine & Versioning
- `POST /api/scheduling/generate` — Runs OR-Tools CP-SAT solver + independent validator.
- `GET /api/scheduling/jobs/{id}` — Inspect solver job status.
- `GET /api/scheduling/timetables` — List generated timetable versions.
- `GET /api/scheduling/timetables/{id}` — Detailed timetable with enriched sessions.
- `POST /api/scheduling/timetables/{id}/validate` — Run independent hard-constraint validation.
- `POST /api/scheduling/timetables/{id}/publish` — Publish validated timetable (archives prior published version).
- `GET /api/scheduling/timetables/{id}/versions` — Immutable version history snapshots.

### Timetable Explorer & Manual Edits
- `GET /api/timetable/batch/{id}`
- `GET /api/timetable/faculty/{id}`
- `GET /api/timetable/room/{id}`
- `PUT /api/timetable/sessions/{id}` — Validates move/swap against all 17 hard constraints; returns `409 Conflict` with exact conflict list + valid alternatives on violation.
- `GET /api/timetable/sessions/{id}/alternatives` — Enumerates conflict-free slots/rooms/faculty.

### Dynamic Conflict Resolution
- `POST /api/conflicts/faculty-unavailability`
- `POST /api/conflicts/room-outage`
- `GET /api/conflicts`
- `POST /api/conflicts/{id}/recommendations`
- `POST /api/conflicts/recommendations/{id}/approve`
- `POST /api/conflicts/recommendations/{id}/reject`

### Soft-Constraint Optimization, Exports & Analytics
- `POST /api/optimization/run` & `GET /api/optimization/results/{id}`
- `GET /api/export/timetable/{id}/pdf?scope=batch|faculty|room|department&entity_id=...`
- `GET /api/export/timetable/{id}/ics?scope=batch|faculty|session&entity_id=...`
- `GET /api/analytics/overview`
- `GET /api/analytics/faculty-utilization`
- `GET /api/analytics/room-utilization`
- `GET /api/analytics/scheduling-quality`
