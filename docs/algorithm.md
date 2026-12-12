# Schedulix — Scheduling & Conflict Resolution Algorithms

## 1. CP-SAT Hard-Constraint Model (`app/scheduling/cpsat_solver.py`)

Schedulix formulates academic timetable generation as a Constraint Programming (CP-SAT) satisfaction problem solved by Google OR-Tools (`ortools.sat.python.cp_model`).

### 1.1 Discretization & Period Blocks (`app/scheduling/slot_builder.py`)
- Working days are filtered by institutional holidays.
- Discrete slots of length `slot_duration_minutes` (default 60 minutes) are constructed within `[start_time, end_time)`.
- Lunch and configured breaks partition each day into continuous `period_block` segments so multi-slot laboratory sessions (`slot_span = 2`) never cross a break.

### 1.2 Hard Constraints Enforced
1. **No faculty double-booking**: `AddNoOverlap` over optional intervals for each faculty.
2. **No room double-booking**: `AddNoOverlap` over optional intervals for each room.
3. **No batch double-booking**: `AddAtMostOne` over `slot_vars` covering each `(batch, slot)`.
4. **Room capacity**: pre-filtered `room.capacity >= batch.student_count`.
5. **Faculty qualification**: pre-filtered via `FacultySubjectQualification`.
6. **Faculty availability**: `AddBoolOr` blocks slots overlapping unavailable days/windows.
7. **Room availability**: `AddBoolOr` blocks slots overlapping unavailable room windows.
8. **Weekly lecture & lab requirements**: exact session counts generated from `weekly_lecture_hours` and `weekly_laboratory_hours`.
9. **Consecutive laboratory slots**: `find_consecutive_slot_group` restricts multi-slot blocks to contiguous same-day, same-`period_block` slots.
10. **Institutional hours, lunch, breaks, holidays**: enforced by `build_time_slots`.
11. **Faculty max weekly workload**: total assigned minutes <= `60 * max_weekly_workload`.
12. **Active rooms & faculty only**: inactive/maintenance rooms and inactive faculty are excluded.

### 1.3 Independent Validator (`app/scheduling/validator.py`)
After solving, `validate_timetable_independently()` verifies all hard constraints directly against persisted sessions and DB records before any schedule can transition to `validated` or `published`.

### 1.4 Known Limitation
The separate soft-constraint optimization feature and soft-objective minimization were intentionally removed. Generated timetables satisfy all hard constraints, though they may not be the most balanced or convenient with respect to idle gaps or daily spread.

---

## 2. Dynamic Minimal-Disruption Conflict Resolution (`app/conflict_resolution/engine.py`)

When a faculty unavailability or room outage is reported:
1. Overlapping sessions are extracted into a `ConflictReport`.
2. Candidate replacements `(day, start_time, faculty, room)` are enumerated in order of minimal disturbance.
3. Bounded backtracking resolves multi-session conflicts jointly while keeping unaffected sessions intact.
4. Every candidate solution is independently validated against the full timetable (ripple-effect analysis) and ranked ascending by weighted `DisruptionScore`.
