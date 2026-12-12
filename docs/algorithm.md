# Schedulix — Scheduling, Conflict Resolution & Optimization Algorithms

## 1. CP-SAT Constraint Optimization Model (`app/scheduling/cpsat_solver.py`)

Schedulix formulates academic timetable generation as a factored Constraint Programming (CP-SAT) problem solved by Google OR-Tools (`ortools.sat.python.cp_model`).

### 1.1 Discretization & Period Blocks (`app/scheduling/slot_builder.py`)
- Working days are filtered by institutional holidays.
- Discrete slots of length `slot_duration_minutes` (default 60 minutes) are constructed within `[start_time, end_time)`.
- Breaks (lunch and `other_breaks`) partition each day into continuous `period_block` segments so multi-slot laboratory sessions (`slot_span = 2`) can never cross lunch or break boundaries.

### 1.2 Decision Variables
For each required teaching session $i$ (`SessionRequirement`):
- `slot_vars[(i, s)]` $\in \{0,1\}$: requirement $i$ starts at slot $s$, constrained by `AddExactlyOne`.
- `start_vars[i]` $\in [0, |S|-1]$: integer start slot linked linearly to `slot_vars`.
- `fac_vars[(i, f)]` $\in \{0,1\}$: eligible qualified faculty $f$ teaches requirement $i$, constrained by `AddExactlyOne`.
- `room_vars[(i, r)]` $\in \{0,1\}$: compatible active room $r$ hosts requirement $i$, constrained by `AddExactlyOne`.
- `OptionalFixedSizeIntervalVar(start_vars[i], span_i, present)` for each $(i, f)$ and $(i, r)$.

### 1.3 Hard Constraints (17 Guarantees)
1. **No faculty double-booking**: `AddNoOverlap` over all optional intervals for each faculty $f$.
2. **No room double-booking**: `AddNoOverlap` over all optional intervals for each room $r$.
3. **No batch double-booking**: `AddAtMostOne` over all `slot_vars` covering atomic slot $u$ for batch $b$.
4. **Room capacity**: pre-filtered `room.capacity >= batch.student_count`.
5. **Faculty qualification**: pre-filtered via `FacultySubjectQualification`.
6. **Faculty availability**: `AddBoolOr([fac_vars[(i,f)].Not(), slot_vars[(i,s)].Not()])` whenever $f$ is unavailable during `[s, s + span)`.
7. **Room availability**: `AddBoolOr([room_vars[(i,r)].Not(), slot_vars[(i,s)].Not()])` whenever $r$ is unavailable.
8. **Weekly lecture & lab requirements**: exact session counts generated from `weekly_lecture_hours` and `weekly_laboratory_hours`.
9. **Consecutive laboratory slots**: `find_consecutive_slot_group` restricts `slot_vars` to contiguous same-day, same-`period_block` groups.
10. **Institutional hours, lunch, breaks, holidays**: enforced by `build_time_slots`.
11. **Faculty max weekly workload**: $\sum_i \text{duration}_i \cdot \text{fac\_vars}[(i,f)] \le 60 \cdot \text{max\_weekly\_workload}_f$.
12. **Inactive/maintenance rooms excluded** prior to variable construction.

### 1.4 Weighted Soft Constraints
- Student idle gaps between first and last class of the day (`student_idle_gaps`).
- Faculty consecutive teaching fatigue for 3+ back-to-back slots (`faculty_consecutive_fatigue`).
- Faculty workload balance ($\max \text{hours} - \min \text{hours}$) (`faculty_workload_balance`).
- Unnecessary room changes for lectures of the same `(batch, subject)` (`room_changes`).
- Daily subject clustering (`weekly_distribution`).
- Preferred morning/afternoon windows (`early_late_preference`).
- Consecutive high-focus demanding subjects (`consecutive_demanding`).

### 1.5 Independent Validator (`app/scheduling/validator.py`)
After solving, `validate_timetable_independently()` re-verifies all hard constraints from scratch against persisted sessions and DB records before any schedule can transition to `validated` or `published`.

---

## 2. Dynamic Minimal-Disruption Conflict Resolution (`app/conflict_resolution/engine.py`)

When a faculty unavailability or room outage is reported:
1. Overlapping sessions are extracted into a `ConflictReport`.
2. Candidate replacements `(day, start_time, faculty, room)` are enumerated in order of minimal disturbance (in-place faculty/room swap first, then same-day shifts, then cross-day moves).
3. Bounded backtracking resolves multi-session conflicts jointly while keeping unaffected sessions intact.
4. Every candidate solution is independently validated against the **entire** timetable (ripple-effect analysis) and checked against the reported outage.
5. Valid proposals are ranked ascending by configurable `DisruptionScore`:
   $$\text{Score} = w_{\text{move}} M + w_{\text{fac}} F + w_{\text{batch}} B + w_{\text{room}} R + w_{\text{gap}} \Delta G + w_{\text{imbal}} \Delta W + w_{\text{time}} \frac{\Delta T}{60} + 35 U_{\text{unaffected}}$$
