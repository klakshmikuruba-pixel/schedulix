from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.scheduling import SessionAlternative, TimetableSessionRead


# --- Student Portal (Public Read-Only) ---


class StudentDepartmentOption(BaseModel):
    id: int
    code: str
    name: str


class StudentSemesterOption(BaseModel):
    id: int
    name: str
    semester_number: int
    academic_year_id: int
    academic_year_name: Optional[str] = None


class StudentBatchOption(BaseModel):
    id: int
    name: str
    department_id: int
    department_code: str
    department_name: str
    semester_id: int
    semester_number: int
    semester_name: str
    academic_year_name: Optional[str] = None
    section: str


class StudentSelectionOptionsResponse(BaseModel):
    departments: List[StudentDepartmentOption]
    semesters: List[StudentSemesterOption]
    batches: List[StudentBatchOption]


class StudentSessionItem(BaseModel):
    id: int
    day_of_week: str
    start_time: str
    end_time: str
    duration_minutes: int
    session_type: str
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    faculty_name: Optional[str] = None
    room_name: Optional[str] = None
    room_building: Optional[str] = None
    room_type: Optional[str] = None
    slot_index: int
    slot_span: int


class StudentTimetableResponse(BaseModel):
    has_published_timetable: bool
    message: Optional[str] = None
    timetable_id: Optional[int] = None
    timetable_name: Optional[str] = None
    timetable_version: Optional[int] = None
    published_at: Optional[datetime] = None
    batch: StudentBatchOption
    working_days: List[str]
    time_slots: List[Dict[str, Any]]
    sessions: List[StudentSessionItem]


# --- Faculty Portal & Admin Faculty Requests ---


class FacultyRequestCreate(BaseModel):
    request_type: Literal["leave_unavailability", "timetable_change"]
    requested_date: Optional[date] = None
    day_of_week: Optional[str] = None
    session_id: Optional[int] = None
    requested_change: Optional[str] = Field(default=None, max_length=500)
    reason: str = Field(..., min_length=3, max_length=1000)
    preferred_day: Optional[str] = None
    preferred_start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    preferred_room_id: Optional[int] = None
    preferred_alternative: Optional[str] = Field(default=None, max_length=500)
    faculty_remarks: Optional[str] = Field(default=None, max_length=500)


class FacultyRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    faculty_id: int
    faculty_name: str
    faculty_email: str
    department_name: Optional[str] = None
    request_type: str
    requested_date: Optional[date] = None
    day_of_week: Optional[str] = None
    timetable_id: Optional[int] = None
    timetable_name: Optional[str] = None
    timetable_status: Optional[str] = None
    session_id: Optional[int] = None
    session_snapshot: Dict[str, Any] = Field(default_factory=dict)
    requested_change: Optional[str] = None
    reason: str
    preferred_day: Optional[str] = None
    preferred_start_time: Optional[str] = None
    preferred_room_id: Optional[int] = None
    preferred_room_name: Optional[str] = None
    preferred_alternative: Optional[str] = None
    faculty_remarks: Optional[str] = None
    status: str
    admin_remarks: Optional[str] = None
    decided_at: Optional[datetime] = None
    applied_changes: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class FacultyRequestSummary(BaseModel):
    total: int
    pending: int
    approved: int
    rejected: int
    resolved: int


class FacultyProfileBrief(BaseModel):
    id: int
    name: str
    email: str
    designation: str
    department_name: Optional[str] = None
    max_weekly_workload: int
    status: str


class FacultyDashboardResponse(BaseModel):
    faculty: FacultyProfileBrief
    timetable_id: Optional[int] = None
    timetable_name: Optional[str] = None
    timetable_status: Optional[str] = None
    timetable_version: Optional[int] = None
    working_days: List[str]
    time_slots: List[Dict[str, Any]]
    today_day: str
    todays_classes: List[TimetableSessionRead]
    upcoming_classes: List[TimetableSessionRead]
    weekly_sessions: List[TimetableSessionRead]
    weekly_teaching_hours: float
    request_summary: FacultyRequestSummary


class FacultyRoomOption(BaseModel):
    id: int
    name: str
    building: str
    room_type: str
    capacity: int


class FacultyRequestDetailResponse(BaseModel):
    request: FacultyRequestRead
    current_session: Optional[TimetableSessionRead] = None
    feasible_alternatives: List[SessionAlternative] = Field(default_factory=list)
    evaluation_notes: List[str] = Field(default_factory=list)


class AdminFacultyRequestDecision(BaseModel):
    decision: Literal["approve", "reject", "resolve"]
    admin_remarks: Optional[str] = Field(default=None, max_length=1000)
    target_day: Optional[str] = None
    target_start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    target_room_id: Optional[int] = None
    target_faculty_id: Optional[int] = None
