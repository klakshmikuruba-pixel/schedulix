# Schedulix — Hackathon Demonstration Guide (8 Live Flows)

Before starting, ensure the database is seeded or ready for CSV import, and both backend (`http://localhost:8000`) and frontend (`http://localhost:5173`) are running.

---

## Demo 1 — CSV Data Ingestion
1. Navigate to **Data Import** (`/import`).
2. Import files from `sample_data/` in order: `departments.csv`, `rooms.csv`, `batches.csv`, `subjects.csv`, `faculty.csv`, `faculty_availability.csv`.
3. Show the validation preview table and confirm each import.
4. Visit **Departments**, **Batches**, **Subjects**, **Faculty**, and **Classrooms & Labs** to verify persisted SQLite records.

## Demo 2 — Automatic CP-SAT Timetable Generation
1. Navigate to **Timetable Generator** (`/generator`).
2. Click **Generate Timetable**.
3. Highlight:
   - Solver status (`OPTIMAL` or `FEASIBLE`), generation time in ms.
   - Required vs. Scheduled sessions (`68/68` or full coverage).
   - Independent Validator: `0` hard-constraint violations across faculty, room, batch, capacity, availability, and consecutive lab checks.
   - Click **Publish Schedule**.

## Demo 3 — Invalid Assignment Rejection (Manual Edit Protection)
1. Open **Timetable Explorer** (`/explorer`).
2. Click any lecture session card to open the editor modal, or drag it onto another occupied slot.
3. Try moving it to a time/faculty/room already occupied by another session.
4. Observe the backend `409 Conflict` alert explaining the exact clash AND listing conflict-free alternative slots.

## Demo 4 — Faculty Unavailability Recovery
1. Navigate to **Conflict Assistant** (`/conflicts`).
2. Choose **Faculty Unavailable**, select a faculty member currently scheduled on Monday morning, and click **Report & Compute Recovery Plans**.
3. Show the detected affected session(s) and ranked recommendations (Rank #1 is usually an in-place qualified faculty swap with minimal disruption).

## Demo 5 — Room / Laboratory Outage
1. Stay on **Conflict Assistant** (`/conflicts`).
2. Switch to **Room Outage**, select `CompLab-1` during one of its scheduled 2-hour lab sessions, and submit.
3. Show compatible backup laboratory (`CompLab-2`) and alternative time slots respecting capacity, equipment (`PC Workstations`), and 2-hour consecutive slot continuity.

## Demo 6 — Minimal-Disruption Rescheduling & Approval
1. Compare Rank #1 vs. Rank #2 proposals (time moves, faculty swaps, room changes, unchanged sessions count, and disruption score).
2. Click **Approve & Apply** on the best recommendation.

## Demo 7 — Multi-View Consistency
1. Return to **Timetable Explorer** (`/explorer`).
2. Switch across **Batch Timetable**, **Faculty Timetable**, and **Room Timetable** tabs for the newly updated session to prove all three views reflect the approved change consistently.

## Demo 8 — Soft Optimization & PDF/ICS Export
1. Navigate to **Optimization** (`/optimization`) and click **Run Optimizer** to view before-and-after quality scores (student idle gaps, faculty workload balance, room utilization, weekly spread).
2. Navigate to **Export Center** (`/exports`), download a **PDF** timetable (Batch/Faculty/Room/Department) and an **ICS** calendar file.
