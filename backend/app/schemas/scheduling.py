from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class TimetableGenerateRequest(BaseModel):
    name: str = Field(default="Master Academic Timetable", min_length=2, max_length=180)
    academic_year_id: Optional[int] = None
    semester_id: Optional[int] = None
    department_id: Optional[int] = None
    time_limit_seconds: int = Field(default=30, ge=2, le=300)


class TimetableSessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timetable_id: int
    batch_id: int
    batch_name: Optional[str] = None
    subject_id: int
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    faculty_id: int
    faculty_name: Optional[str] = None
    room_id: int
    room_name: Optional[str] = None
    room_building: Optional[str] = None
    room_type: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    day_of_week: str
    start_time: str
    end_time: str
    duration_minutes: int
    session_type: str
    slot_index: int
    slot_span: int
    is_locked: bool
    status: str
    notes: Optional[str] = None


class TimetableSessionUpdate(BaseModel):
    day_of_week: Optional[str] = None
    start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    room_id: Optional[int] = None
    faculty_id: Optional[int] = None
    notes: Optional[str] = None


class ValidationReport(BaseModel):
    is_valid: bool
    hard_constraint_violations: int
    faculty_conflicts: int
    room_conflicts: int
    batch_conflicts: int
    capacity_violations: int
    qualification_violations: int
    availability_violations: int
    workload_violations: int
    requirement_violations: int
    lab_continuity_violations: int
    institutional_hour_violations: int
    inactive_room_violations: int
    violations: List[Dict[str, Any]] = Field(default_factory=list)


class TimetableRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    version: int
    academic_year_id: Optional[int] = None
    semester_id: Optional[int] = None
    department_id: Optional[int] = None
    academic_year_name: Optional[str] = None
    semester_name: Optional[str] = None
    semester_number: Optional[int] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    batch_names: List[str] = Field(default_factory=list)
    status: str
    solver_status: str
    generation_time_ms: float
    quality_score: float
    soft_penalty: float
    required_sessions_count: int
    scheduled_sessions_count: int
    unscheduled_sessions_count: int
    validation_summary: Dict[str, Any] = Field(default_factory=dict)
    diagnostics: List[str] = Field(default_factory=list)
    created_by: str
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class TimetableDetailRead(TimetableRead):
    sessions: List[TimetableSessionRead] = Field(default_factory=list)


class SchedulingJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timetable_id: Optional[int] = None
    job_type: str
    status: str
    solver_status: Optional[str] = None
    progress_percent: int
    message: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    result_summary: Dict[str, Any] = Field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class TimetableVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timetable_id: int
    version_number: int
    action: str
    summary: str
    snapshot: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SessionAlternative(BaseModel):
    day_of_week: str
    start_time: str
    end_time: str
    room_id: int
    room_name: str
    faculty_id: int
    faculty_name: str
