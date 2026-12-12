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
    soft_weights_override: Optional[Dict[str, int]] = None,
    warm_start_sessions: Optional[List[Any]] = None,
) -> SolveResult:
    """
    Construct and solve a factored Google OR-Tools CP-SAT model using
    OptionalIntervalVars + AddNoOverlap for zero-clash academic scheduling.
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
    weights = dict(config.solver_weights or {})
    if soft_weights_override:
        weights.update(soft_weights_override)

    w_gap = int(weights.get("student_idle_gaps", 10))
    w_fatigue = int(weights.get("faculty_consecutive_fatigue", 8))
    w_balance = int(weights.get("faculty_workload_balance", 6))
    w_room_chg = int(weights.get("room_changes", 5))
    w_dist = int(weights.get("weekly_distribution", 7))
    w_pref = int(weights.get("early_late_preference", 4))
    w_demanding = int(weights.get("consecutive_demanding", 5))

    # Factored decision variables
    slot_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    fac_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    room_vars: Dict[Tuple[int, int], cp_model.IntVar] = {}
    start_vars: Dict[int, cp_model.IntVar] = {}

    fac_intervals: Dict[int, List[cp_model.IntervalVar]] = defaultdict(list)
    room_intervals: Dict[int, List[cp_model.IntervalVar]] = defaultdict(list)
    batch_slot_cover: Dict[Tuple[int, int], List[cp_model.IntVar]] = defaultdict(list)
    batch_dem_cover: Dict[Tuple[int, int], List[cp_model.IntVar]] = defaultdict(list)
    fac_load_terms: Dict[int, List[Tuple[cp_model.IntVar, int]]] = defaultdict(list)
    batch_subj_day_vars: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = defaultdict(list)
    batch_subj_lec_rooms: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = defaultdict(list)
    fac_slot_cover: Dict[Tuple[int, int], List[cp_model.IntVar]] = defaultdict(list)

    objective_terms: List[Any] = []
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

            batch_subj_day_vars[(req.batch.id, req.subject.id, grp[0].day_index)].append(sv)
            for sl in grp:
                batch_slot_cover[(req.batch.id, sl.slot_id)].append(sv)
                if req.subject.is_demanding:
                    batch_dem_cover[(req.batch.id, sl.slot_id)].append(sv)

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

            # Soft preference for morning/afternoon
            if w_pref > 0 and fac.preferred_time_window in ("morning", "afternoon"):
                for grp in groups:
                    sid = grp[0].slot_id
                    if not fac_slot_ok.get((ri, fac.id, sid), False):
                        continue
                    wants_morning = fac.preferred_time_window == "morning" and grp[0].period_block > 0
                    wants_afternoon = fac.preferred_time_window == "afternoon" and grp[0].period_block == 0
                    if wants_morning or wants_afternoon:
                        pen_b = model.NewBoolVar(f"pref_{ri}_{fac.id}_{sid}")
                        model.Add(pen_b >= fv + slot_vars[(ri, sid)] - 1)
                        objective_terms.append((w_pref * 2) * pen_b)

            # Link for faculty fatigue if enabled
            if w_fatigue > 0:
                for grp in groups:
                    sid = grp[0].slot_id
                    if not fac_slot_ok.get((ri, fac.id, sid), False):
                        continue
                    sv = slot_vars[(ri, sid)]
                    fs_active = model.NewBoolVar(f"fs_{ri}_{fac.id}_{sid}")
                    model.Add(fs_active <= fv)
                    model.Add(fs_active <= sv)
                    model.Add(fs_active >= fv + sv - 1)
                    for sl in grp:
                        fac_slot_cover[(fac.id, sl.slot_id)].append(fs_active)

        model.AddExactlyOne(f_bools)

        r_bools: List[cp_model.IntVar] = []
        for rm in rms:
            rv = model.NewBoolVar(f"r_{ri}_{rm.id}")
            room_vars[(ri, rm.id)] = rv
            r_bools.append(rv)
            if req.session_type == "lecture":
                batch_subj_lec_rooms[(req.batch.id, req.subject.id, rm.id)].append(rv)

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

    slots_by_day: Dict[int, List[TimeSlot]] = defaultdict(list)
    for sl in slots:
        slots_by_day[sl.day_index].append(sl)
    batch_ids = sorted({r.batch.id for r in requirements})

    # Soft constraint 1: Minimize student idle gaps
    if w_gap > 0:
        batch_occ: Dict[Tuple[int, int], cp_model.IntVar] = {}
        for bid in batch_ids:
            for sl in slots:
                v_list = batch_slot_cover.get((bid, sl.slot_id), [])
                if v_list:
                    occ = model.NewBoolVar(f"bo_{bid}_{sl.slot_id}")
                    model.Add(occ == sum(v_list))
                    batch_occ[(bid, sl.slot_id)] = occ

        for bid in batch_ids:
            for d_idx, day_slots in slots_by_day.items():
                if len(day_slots) < 3:
                    continue
                occ_list = [batch_occ.get((bid, sl.slot_id)) for sl in day_slots]
                for k in range(1, len(day_slots) - 1):
                    left_vars = [v for v in occ_list[:k] if v is not None]
                    right_vars = [v for v in occ_list[k + 1 :] if v is not None]
                    if not left_vars or not right_vars:
                        continue
                    hb = model.NewBoolVar(f"hb_{bid}_{d_idx}_{k}")
                    ha = model.NewBoolVar(f"ha_{bid}_{d_idx}_{k}")
                    model.AddMaxEquality(hb, left_vars)
                    model.AddMaxEquality(ha, right_vars)
                    gap = model.NewBoolVar(f"gap_{bid}_{d_idx}_{k}")
                    mid_occ = occ_list[k]
                    if mid_occ is not None:
                        model.Add(gap >= hb + ha - mid_occ - 1)
                    else:
                        model.Add(gap >= hb + ha - 1)
                    objective_terms.append(w_gap * gap)

    # Soft constraint 2: Minimize consecutive faculty fatigue (3+ consecutive slots)
    if w_fatigue > 0:
        fac_occ: Dict[Tuple[int, int], cp_model.IntVar] = {}
        for (fid, sid), v_list in fac_slot_cover.items():
            occ = model.NewBoolVar(f"fo_{fid}_{sid}")
            model.Add(occ == sum(v_list))
            fac_occ[(fid, sid)] = occ

        for fid in fac_load_terms.keys():
            for d_idx, day_slots in slots_by_day.items():
                for k in range(len(day_slots) - 2):
                    o0 = fac_occ.get((fid, day_slots[k].slot_id))
                    o1 = fac_occ.get((fid, day_slots[k + 1].slot_id))
                    o2 = fac_occ.get((fid, day_slots[k + 2].slot_id))
                    if o0 is not None and o1 is not None and o2 is not None:
                        fat = model.NewBoolVar(f"fat_{fid}_{d_idx}_{k}")
                        model.Add(fat >= o0 + o1 + o2 - 2)
                        objective_terms.append(w_fatigue * fat)

    # Soft constraint 3: Balance faculty workload
    if w_balance > 0 and len(fac_load_terms) >= 2:
        load_hours_vars: List[cp_model.IntVar] = []
        for fid, terms in fac_load_terms.items():
            max_h = fac_by_id[fid].max_weekly_workload
            lh = model.NewIntVar(0, max_h, f"fl_{fid}")
            model.Add(lh * 60 == sum(v * mins for v, mins in terms))
            load_hours_vars.append(lh)
        max_lh = model.NewIntVar(0, 45, "max_lh")
        min_lh = model.NewIntVar(0, 45, "min_lh")
        model.AddMaxEquality(max_lh, load_hours_vars)
        model.AddMinEquality(min_lh, load_hours_vars)
        objective_terms.append(w_balance * (max_lh - min_lh))

    # Soft constraint 4: Minimize room changes for same batch+subject lectures
    if w_room_chg > 0:
        rooms_by_bs: Dict[Tuple[int, int], List[cp_model.IntVar]] = defaultdict(list)
        for (bid, sid, rid), rv_list in batch_subj_lec_rooms.items():
            used = model.NewBoolVar(f"ur_{bid}_{sid}_{rid}")
            model.AddMaxEquality(used, rv_list)
            rooms_by_bs[(bid, sid)].append(used)
        for (bid, sid), u_list in rooms_by_bs.items():
            if len(u_list) > 1:
                ex_r = model.NewIntVar(0, len(u_list), f"exr_{bid}_{sid}")
                model.Add(ex_r >= sum(u_list) - 1)
                objective_terms.append(w_room_chg * ex_r)

    # Soft constraint 5: Weekly distribution
    if w_dist > 0:
        for (bid, sid, d_idx), sv_list in batch_subj_day_vars.items():
            if len(sv_list) > 1:
                ex_d = model.NewIntVar(0, len(sv_list), f"exd_{bid}_{sid}_{d_idx}")
                model.Add(ex_d >= sum(sv_list) - 1)
                objective_terms.append(w_dist * ex_d)

    # Soft constraint 7: Avoid consecutive demanding sessions
    if w_demanding > 0:
        for bid in batch_ids:
            for d_idx, day_slots in slots_by_day.items():
                for k in range(len(day_slots) - 1):
                    s1, s2 = day_slots[k], day_slots[k + 1]
                    if s1.period_block != s2.period_block:
                        continue
                    v1 = batch_dem_cover.get((bid, s1.slot_id), [])
                    v2 = batch_dem_cover.get((bid, s2.slot_id), [])
                    if v1 and v2:
                        pv = model.NewBoolVar(f"dem_{bid}_{d_idx}_{k}")
                        model.Add(pv >= sum(v1) + sum(v2) - 1)
                        objective_terms.append(w_demanding * pv)

    if objective_terms:
        model.Minimize(sum(objective_terms))

    # Optional warm-start hints
    if warm_start_sessions:
        slot_by_key = {(s.day_of_week, s.start_time): s.slot_id for s in slots}
        remaining = [
            (s.batch_id, s.subject_id, s.session_type, s.faculty_id, s.room_id, s.day_of_week, s.start_time)
            for s in warm_start_sessions
        ]
        for req in requirements:
            ri = req.req_index
            match_idx = None
            for h_idx, h in enumerate(remaining):
                if h[0] == req.batch.id and h[1] == req.subject.id and h[2] == req.session_type:
                    match_idx = h_idx
                    break
            if match_idx is not None:
                h = remaining.pop(match_idx)
                target_sid = slot_by_key.get((h[5], h[6]))
                if target_sid is not None and (ri, target_sid) in slot_vars:
                    model.AddHint(start_vars[ri], target_sid)
                    model.AddHint(slot_vars[(ri, target_sid)], 1)
                if (ri, h[3]) in fac_vars:
                    model.AddHint(fac_vars[(ri, h[3])], 1)
                if (ri, h[4]) in room_vars:
                    model.AddHint(room_vars[(ri, h[4])], 1)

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
        objective_value=float(solver.ObjectiveValue()) if objective_terms else 0.0,
        diagnostics=diagnostics,
    )
