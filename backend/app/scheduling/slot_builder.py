from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

from app.models import InstitutionalConfiguration
from app.utils.time_utils import (
    intervals_overlap,
    minutes_to_time_str,
    normalize_day_name,
    parse_time_minutes,
)


@dataclass(frozen=True)
class TimeSlot:
    """Discrete schedulable institutional time slot."""

    slot_id: int
    day_of_week: str
    day_index: int
    slot_index: int
    start_min: int
    end_min: int
    start_time: str
    end_time: str
    period_block: int


def build_time_slots(config: InstitutionalConfiguration) -> Tuple[List[TimeSlot], List[str]]:
    """
    Build all valid discrete teaching slots from institutional hours, breaks, and holidays.
    Slots separated by lunch or other breaks receive different `period_block` values so
    multi-slot labs never span across a break.
    """
    holiday_days: Set[str] = set()
    for h in config.holidays or []:
        if isinstance(h, dict) and h.get("day_of_week"):
            holiday_days.add(normalize_day_name(str(h["day_of_week"])))

    working_days = [
        normalize_day_name(d)
        for d in (config.working_days or ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"])
        if normalize_day_name(d) not in holiday_days
    ]

    start_min = parse_time_minutes(config.start_time)
    end_min = parse_time_minutes(config.end_time)
    step = config.slot_duration_minutes

    breaks: List[Tuple[int, int]] = []
    if config.lunch_break_start and config.lunch_break_end:
        breaks.append(
            (parse_time_minutes(config.lunch_break_start), parse_time_minutes(config.lunch_break_end))
        )
    for br in config.other_breaks or []:
        if isinstance(br, dict) and br.get("start_time") and br.get("end_time"):
            breaks.append(
                (parse_time_minutes(br["start_time"]), parse_time_minutes(br["end_time"]))
            )

    slots: List[TimeSlot] = []
    slot_id = 0

    for day_idx, day_name in enumerate(working_days):
        cursor = start_min
        slot_idx = 0
        period_block = 0
        just_crossed_break = False

        while cursor + step <= end_min:
            slot_end = cursor + step
            overlaps_break = any(
                intervals_overlap(cursor, slot_end, b_start, b_end) for b_start, b_end in breaks
            )
            if overlaps_break:
                # Jump to the end of the overlapping break if aligned, else advance by step
                overlapping_ends = [
                    b_end for b_start, b_end in breaks if intervals_overlap(cursor, slot_end, b_start, b_end)
                ]
                cursor = max(overlapping_ends) if overlapping_ends else slot_end
                if not just_crossed_break and slot_idx > 0:
                    period_block += 1
                just_crossed_break = True
                continue

            just_crossed_break = False
            slots.append(
                TimeSlot(
                    slot_id=slot_id,
                    day_of_week=day_name,
                    day_index=day_idx,
                    slot_index=slot_idx,
                    start_min=cursor,
                    end_min=slot_end,
                    start_time=minutes_to_time_str(cursor),
                    end_time=minutes_to_time_str(slot_end),
                    period_block=period_block,
                )
            )
            slot_id += 1
            slot_idx += 1
            cursor = slot_end

    return slots, working_days


def find_consecutive_slot_group(
    slots: List[TimeSlot], start_slot_id: int, span: int
) -> List[TimeSlot]:
    """
    Return the list of `span` consecutive slots starting at `start_slot_id`
    if they belong to the same day and same continuous period_block; else [].
    """
    if span <= 0 or start_slot_id < 0 or start_slot_id + span > len(slots):
        return []
    group = slots[start_slot_id : start_slot_id + span]
    first = group[0]
    for idx, sl in enumerate(group):
        if sl.day_index != first.day_index or sl.period_block != first.period_block:
            return []
        if idx > 0 and sl.start_min != group[idx - 1].end_min:
            return []
    return group


def build_slot_lookup(slots: List[TimeSlot]) -> Dict[Tuple[str, str], TimeSlot]:
    """Map (day_of_week, start_time) -> TimeSlot."""
    return {(s.day_of_week, s.start_time): s for s in slots}
