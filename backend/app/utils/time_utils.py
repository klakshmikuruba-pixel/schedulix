from datetime import time


def parse_time_minutes(value: str) -> int:
    """Convert HH:MM string to minutes since midnight."""
    parts = value.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid time format '{value}', expected HH:MM")
    hours = int(parts[0])
    minutes = int(parts[1])
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise ValueError(f"Time out of range '{value}'")
    return hours * 60 + minutes


def minutes_to_time_str(total_minutes: int) -> str:
    """Convert minutes since midnight to HH:MM string."""
    hours = total_minutes // 60
    minutes = total_minutes % 60
    return f"{hours:02d}:{minutes:02d}"


def parse_time_obj(value: str) -> time:
    """Convert HH:MM string to datetime.time."""
    mins = parse_time_minutes(value)
    return time(hour=mins // 60, minute=mins % 60)


def intervals_overlap(start_a: int, end_a: int, start_b: int, end_b: int) -> bool:
    """Return True if two [start, end) minute intervals overlap."""
    return start_a < end_b and start_b < end_a


def normalize_day_name(day: str) -> str:
    """Normalize day strings like 'mon', 'MONDAY', 'Monday' to title case weekday."""
    mapping = {
        "mon": "Monday",
        "monday": "Monday",
        "tue": "Tuesday",
        "tues": "Tuesday",
        "tuesday": "Tuesday",
        "wed": "Wednesday",
        "wednesday": "Wednesday",
        "thu": "Thursday",
        "thur": "Thursday",
        "thurs": "Thursday",
        "thursday": "Thursday",
        "fri": "Friday",
        "friday": "Friday",
        "sat": "Saturday",
        "saturday": "Saturday",
        "sun": "Sunday",
        "sunday": "Sunday",
    }
    key = day.strip().lower()
    return mapping.get(key, day.strip().title())
