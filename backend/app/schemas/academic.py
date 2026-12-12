from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

VALID_ROOM_TYPES = (
    "Classroom",
    "Computer Laboratory",
    "Science Laboratory",
    "Seminar Hall",
)


class BatchBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    department_id: int
    academic_year_id: int
    semester_id: int
    section: str = Field(default="A", min_length=1, max_length=20)
    student_count: int = Field(default=60, ge=1, le=500)
    status: str = Field(default="active", pattern="^(active|inactive)$")


class BatchCreate(BatchBase):
    pass


class BatchUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    department_id: Optional[int] = None
    academic_year_id: Optional[int] = None
    semester_id: Optional[int] = None
    section: Optional[str] = Field(default=None, min_length=1, max_length=20)
    student_count: Optional[int] = Field(default=None, ge=1, le=500)
    status: Optional[str] = Field(default=None, pattern="^(active|inactive)$")


class BatchRead(BatchBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    academic_year_name: Optional[str] = None
    semester_name: Optional[str] = None
    semester_number: Optional[int] = None
    created_at: datetime
    updated_at: datetime


class SubjectBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=180)
    department_id: int
    semester_id: Optional[int] = None
    semester_number: int = Field(default=1, ge=1, le=12)
    subject_type: str = Field(default="theory")
    weekly_lecture_hours: int = Field(default=3, ge=0, le=20)
    weekly_laboratory_hours: int = Field(default=0, ge=0, le=20)
    lecture_duration: int = Field(default=60, ge=30, le=180)
    laboratory_duration: int = Field(default=120, ge=60, le=240)
    required_room_type: str = Field(default="Classroom")
    required_lab_room_type: Optional[str] = Field(default="Computer Laboratory")
    equipment_requirements: List[str] = Field(default_factory=list)
    is_demanding: bool = False


class SubjectCreate(SubjectBase):
    qualified_faculty_ids: List[int] = Field(default_factory=list)


class SubjectUpdate(BaseModel):
    code: Optional[str] = Field(default=None, min_length=2, max_length=30)
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    department_id: Optional[int] = None
    semester_id: Optional[int] = None
    semester_number: Optional[int] = Field(default=None, ge=1, le=12)
    subject_type: Optional[str] = None
    weekly_lecture_hours: Optional[int] = Field(default=None, ge=0, le=20)
    weekly_laboratory_hours: Optional[int] = Field(default=None, ge=0, le=20)
    lecture_duration: Optional[int] = Field(default=None, ge=30, le=180)
    laboratory_duration: Optional[int] = Field(default=None, ge=60, le=240)
    required_room_type: Optional[str] = None
    required_lab_room_type: Optional[str] = None
    equipment_requirements: Optional[List[str]] = None
    is_demanding: Optional[bool] = None
    qualified_faculty_ids: Optional[List[int]] = None


class QualifiedFacultySummary(BaseModel):
    id: int
    name: str
    email: str


class SubjectRead(SubjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_name: Optional[str] = None
    semester_name: Optional[str] = None
    qualified_faculty_ids: List[int] = Field(default_factory=list)
    qualified_faculty: List[QualifiedFacultySummary] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AvailabilityWindowSchema(BaseModel):
    day_of_week: str
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    is_available: bool = True
    preference_weight: int = 0


class FacultyBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    department_id: int
    designation: str = Field(default="Assistant Professor", min_length=2, max_length=100)
    max_weekly_workload: int = Field(default=18, ge=1, le=45)
    unavailable_days: List[str] = Field(default_factory=list)
    unavailable_time_slots: List[Dict[str, Any]] = Field(default_factory=list)
    preferred_time_window: Optional[str] = None
    status: str = Field(default="active", pattern="^(active|inactive)$")


class FacultyCreate(FacultyBase):
    qualified_subject_ids: List[int] = Field(default_factory=list)
    availability_windows: List[AvailabilityWindowSchema] = Field(default_factory=list)
    account_password: Optional[str] = Field(default=None, min_length=6, max_length=128)


class FacultyUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    department_id: Optional[int] = None
    designation: Optional[str] = None
    max_weekly_workload: Optional[int] = Field(default=None, ge=1, le=45)
    unavailable_days: Optional[List[str]] = None
    unavailable_time_slots: Optional[List[Dict[str, Any]]] = None
    preferred_time_window: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(active|inactive)$")
    qualified_subject_ids: Optional[List[int]] = None
    availability_windows: Optional[List[AvailabilityWindowSchema]] = None


class QualifiedSubjectSummary(BaseModel):
    id: int
    code: str
    name: str


class FacultyRead(FacultyBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_name: Optional[str] = None
    qualified_subject_ids: List[int] = Field(default_factory=list)
    qualified_subjects: List[QualifiedSubjectSummary] = Field(default_factory=list)
    availability_windows: List[AvailabilityWindowSchema] = Field(default_factory=list)
    has_account: bool = False
    can_delete: bool = True
    delete_block_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class RoomAvailabilitySchema(BaseModel):
    day_of_week: str
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    is_available: bool = True


class RoomBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    building: str = Field(default="Main Block", min_length=1, max_length=100)
    room_type: str = Field(default="Classroom")
    capacity: int = Field(default=60, ge=1, le=1000)
    equipment: List[str] = Field(default_factory=list)
    operational_status: str = Field(default="active", pattern="^(active|maintenance|inactive)$")


class RoomCreate(RoomBase):
    availability_windows: List[RoomAvailabilitySchema] = Field(default_factory=list)


class RoomUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    building: Optional[str] = None
    room_type: Optional[str] = None
    capacity: Optional[int] = Field(default=None, ge=1, le=1000)
    equipment: Optional[List[str]] = None
    operational_status: Optional[str] = Field(default=None, pattern="^(active|maintenance|inactive)$")
    availability_windows: Optional[List[RoomAvailabilitySchema]] = None


class RoomRead(RoomBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    availability_windows: List[RoomAvailabilitySchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
