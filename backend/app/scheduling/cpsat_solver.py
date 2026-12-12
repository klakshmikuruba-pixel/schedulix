from collections import defaultdict
from dataclasses import dataclass
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from ortools.sat.python import cp_model

from app.models import Faculty, InstitutionalConfiguration, Room
from app.scheduling.requirements import (
    SessionRequirement,
    is_faculty_available_for_window,
    is_room_available_for_window,
    is_room_compatible,
)
from app.scheduling.slot_builder import TimeSlot, build_time_slots, find_consecutive_slot_group


@dataclass
class SolvedAssignment:
    requirement: SessionRequirement
    faculty: Faculty
    room: Room
    start_slot: TimeSlot
    end_slot: TimeSlot


@dataclass
class SolveResult:
    solver_status: str  # OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN, MODEL_INVALID
    assignments: List[SolvedAssignment]
    generation_time_ms: float
    objective_value: Optional[float]
    diagnostics: List[str]


def solve_timetable_cpsat(
    requirements: List[SessionRequirement],
    faculty_list: List[Faculty],
    rooms: List[Room],
    config: InstitutionalConfiguration,
    time_limit_seconds: int = 30,
) -> SolveResult:
    """
    Construct and solve a factored Google OR-Tools CP-SAT model using
    OptionalIntervalVars + AddNoOverlap for zero-clash academic scheduling
    enforcing all hard constraints.
    """
    t0 = time.perf_counter()
    diagnostics: List[str] = []

    if not requirements:
        return SolveResult(
            solver_status="INFEASIBLE",
            assignments=[],
            generation_time_ms=0.0,
            objective_value=None,
            diagnostics=["No teaching session requirements were generated from the current dataset."],
        )

    slots, _ = build_time_slots(config)
    if not slots:
        return SolveResult(
            solver_status="INFEASIBLE",
            assignments=[],
            generation_time_ms=0.0,
            objective_value=None,
            diagnostics=["No schedulable time slots exist within institutional hours and breaks."],
        )

    qual_faculty_by_subject: Dict[int, List[Faculty]] = defaultdict(list)
    for fac in faculty_list:
        if fac.status == "active":
            for q in fac.qualifications:
                qual_faculty_by_subject[q.subject_id].append(fac)

    # Pre-solve feasibility & candidate domain extraction
    req_elig_fac: Dict[int, List[Faculty]] = {}
    req_compat_rooms: Dict[int, List[Room]] = {}
    req_slot_groups: Dict[int, List[List[TimeSlot]]] = {}
    fac_slot_ok: Dict[Tuple[int, int, int], bool] = {}  # (req_idx, fac_id, start_slot_id)
    room_slot_ok: Dict[Tuple[int, int, int], bool] = {}  # (req_idx, room_id, start_slot_id)
    pre_solve_infeasible = False

    for req in requirements:
        elig_fac = qual_faculty_by_subject.get(req.subject.id, [])
        if not elig_fac:
            diagnostics.append(
                f"Infeasible: No active qualified faculty found for subject {req.subject.code} ({req.subject.name})."
            )
            pre_solve_infeasible = True
            continue

        compat_rooms = [r for r in rooms if is_room_compatible(r, req)]
        if not compat_rooms:
            diagnostics.append(
                f"Infeasible: No active compatible room (type='{req.required_room_type}', capacity>={req.batch.student_count}, equipment={req.required_equipment}) for batch {req.batch.name} / {req.subject.code}."
            )
            pre_solve_infeasible = True
            continue

        valid_groups: List[List[TimeSlot]] = []
        valid_fac_ids: Set[int] = set()
        valid_room_ids: Set[int] = set()

        for sl in slots:
            grp = find_consecutive_slot_group(slots, sl.slot_id, req.slot_span)
            if not grp:
                continue
            day = grp[0].day_of_week
            s_min, e_min = grp[0].start_min, grp[-1].end_min

            f_ok = [f for f in elig_fac if is_faculty_available_for_window(f, day, s_min, e_min)]
            r_ok = [r for r in compat_rooms if is_room_available_for_window(r, day, s_min, e_min)]
            if f_ok and r_ok:
                valid_groups.append(grp)
                for f in f_ok:
                    valid_fac_ids.add(f.id)
                    fac_slot_ok[(req.req_index, f.id, sl.slot_id)] = True
                for r in r_ok:
                    valid_room_ids.add(r.id)
                    room_slot_ok[(req.req_index, r.id, sl.slot_id)] = True

        if not valid_groups:
            diagnostics.append(
                f"Infeasible: Zero overlapping faculty+room availability slots for {req.batch.name} - {req.subject.code} ({req.session_type})."
            )
            pre_solve_infeasible = True
            continue

        req_elig_fac[req.req_index] = [f for f in elig_fac if f.id in valid_fac_ids]
        req_compat_rooms[req.req_index] = [r for r in compat_rooms if r.id in valid_room_ids]
        req_slot_groups[req.req_index] = valid_groups

    if pre_solve_infeasible:
        elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
        return SolveResult(
            solver_status="INFEASIBLE",
            assignments=[],
            generation_time_ms=elapsed,
            objective_value=None,
            diagnostics=diagnostics,
        )

    total_required_minutes = sum(r.duration_minutes for r in requirements)
    total_fac_capacity = sum(f.max_weekly_workload * 60 for f in faculty_list if f.status == "active")
    if total_required_minutes > total_fac_capacity:
        diagnostics.append(
            f"Infeasible: Total required teaching hours ({total_required_minutes/60:.1f}h) exceed total active faculty capacity ({total_fac_capacity/60:.1f}h)."
        )
        return SolveResult(
            solver_status="INFEASIBLE",
            assignments=[],
            generation_time_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            objective_value=None,
            diagnostics=diagnostics,
        )

    model = cp_model.CpModel()

    # Factored decision variables
    slot_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    fac_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    room_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    start_vars: Dict[int, cp_model.IntVar] = {}

    fac_intervals: Dict[int, List[cp_model.IntervalVar]] = defaultdict(list)
    room_intervals: Dict[int, List[cp_model.IntervalVar]] = defaultdict(list)
    batch_slot_cover: Dict[Tuple[int, int], List[cp_model.IntVar]] = defaultdict(list)
    fac_load_terms: Dict[int, List[Tuple[cp_model.IntVar, int]]] = defaultdict(list)

    num_slots = len(slots)

    for req in requirements:
        ri = req.req_index
        groups = req_slot_groups[ri]
        facs = req_elig_fac[ri]
        rms = req_compat_rooms[ri]

        s_var = model.NewIntVar(0, num_slots - 1, f"start_{ri}")
        start_vars[ri] = s_var

        s_bools: List[cp_model.IntVar] = []
        s_expr_terms: List[Any] = []
        for grp in groups:
            sid = grp[0].slot_id
            sv = model.NewBoolVar(f"s_{ri}_{sid}")
            slot_vars[(ri, sid)] = sv
            s_bools.append(sv)
            s_expr_terms.append(sid * sv)

            for sl in grp:
                batch_slot_cover[(req.batch.id, sl.slot_id)].append(sv)

        model.AddExactlyOne(s_bools)
        model.Add(s_var == sum(s_expr_terms))

        f_bools: List[cp_model.IntVar] = []
        for fac in facs:
            fv = model.NewBoolVar(f"f_{ri}_{fac.id}")
            fac_vars[(ri, fac.id)] = fv
            f_bools.append(fv)
            fac_load_terms[fac.id].append((fv, req.duration_minutes))

            # Optional interval for NoOverlap
            f_int = model.NewOptionalFixedSizeIntervalVar(
                s_var, req.slot_span, fv, f"fint_{ri}_{fac.id}"
            )
            fac_intervals[fac.id].append(f_int)

            # Enforce faculty availability at each slot start
            for grp in groups:
                sid = grp[0].slot_id
                if not fac_slot_ok.get((ri, fac.id, sid), False):
                    model.AddBoolOr([fv.Not(), slot_vars[(ri, sid)].Not()])

        model.AddExactlyOne(f_bools)

        r_bools: List[cp_model.IntVar] = []
        for rm in rms:
            rv = model.NewBoolVar(f"r_{ri}_{rm.id}")
            room_vars[(ri, rm.id)] = rv
            r_bools.append(rv)

            r_int = model.NewOptionalFixedSizeIntervalVar(
                s_var, req.slot_span, rv, f"rint_{ri}_{rm.id}"
            )
            room_intervals[rm.id].append(r_int)

            for grp in groups:
                sid = grp[0].slot_id
                if not room_slot_ok.get((ri, rm.id, sid), False):
                    model.AddBoolOr([rv.Not(), slot_vars[(ri, sid)].Not()])

        model.AddExactlyOne(r_bools)

    # Hard constraint 1: No faculty double-booking
    for fid, intervals in fac_intervals.items():
        if len(intervals) > 1:
            model.AddNoOverlap(intervals)

    # Hard constraint 2: No room double-booking
    for rid, intervals in room_intervals.items():
        if len(intervals) > 1:
            model.AddNoOverlap(intervals)

    # Hard constraint 3: No batch double-booking
    for (_, _), sv_list in batch_slot_cover.items():
        if len(sv_list) > 1:
            model.AddAtMostOne(sv_list)

    # Hard constraint 14: Faculty maximum weekly workload
    fac_by_id = {f.id: f for f in faculty_list}
    for fid, terms in fac_load_terms.items():
        fac = fac_by_id[fid]
        model.Add(sum(v * mins for v, mins in terms) <= fac.max_weekly_workload * 60)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_seconds)
    solver.parameters.num_search_workers = 4
    solver.parameters.random_seed = 42

    status_code = solver.Solve(model)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    status_map = {
        cp_model.OPTIMAL: "OPTIMAL",
        cp_model.FEASIBLE: "FEASIBLE",
        cp_model.INFEASIBLE: "INFEASIBLE",
        cp_model.UNKNOWN: "UNKNOWN",
        cp_model.MODEL_INVALID: "MODEL_INVALID",
    }
    status_str = status_map.get(status_code, "UNKNOWN")

    if status_code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        if status_code == cp_model.INFEASIBLE:
            diagnostics.append(
                "CP-SAT proved no schedule satisfies all hard constraints simultaneously."
            )
        elif status_code == cp_model.UNKNOWN:
            diagnostics.append(
                f"CP-SAT reached the {time_limit_seconds}s time limit without finding a feasible solution."
            )
        elif status_code == cp_model.MODEL_INVALID:
            diagnostics.append("CP-SAT reported an invalid model configuration.")
        return SolveResult(
            solver_status=status_str,
            assignments=[],
            generation_time_ms=elapsed_ms,
            objective_value=None,
            diagnostics=diagnostics,
        )

    assignments: List[SolvedAssignment] = []
    for req in requirements:
        ri = req.req_index
        chosen_grp = next(
            grp for grp in req_slot_groups[ri] if solver.BooleanValue(slot_vars[(ri, grp[0].slot_id)])
        )
        chosen_fac = next(
            fac for fac in req_elig_fac[ri] if solver.BooleanValue(fac_vars[(ri, fac.id)])
        )
        chosen_room = next(
            rm for rm in req_compat_rooms[ri] if solver.BooleanValue(room_vars[(ri, rm.id)])
        )
        assignments.append(
            SolvedAssignment(
                requirement=req,
                faculty=chosen_fac,
                room=chosen_room,
                start_slot=chosen_grp[0],
                end_slot=chosen_grp[-1],
            )
        )

    if status_str == "OPTIMAL":
        diagnostics.append("CP-SAT found a mathematically proven optimal schedule.")
    else:
        diagnostics.append(
            "CP-SAT found a valid feasible schedule within the time limit (optimality not yet proven)."
        )

    return SolveResult(
        solver_status=status_str,
        assignments=assignments,
        generation_time_ms=elapsed_ms,
        objective_value=0.0,
        diagnostics=diagnostics,
    )
