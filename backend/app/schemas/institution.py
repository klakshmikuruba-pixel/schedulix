from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DepartmentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: str = Field(..., min_length=2, max_length=20)
    description: Optional[str] = None
    status: str = Field(default="active", pattern="^(active|inactive)$")


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    code: Optional[str] = Field(default=None, min_length=2, max_length=20)
    description: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(active|inactive)$")


class DepartmentRead(DepartmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class AcademicYearBase(BaseModel):
    name: str = Field(..., min_length=4, max_length=50)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: bool = False
    status: str = Field(default="active", pattern="^(active|archived)$")


class AcademicYearCreate(AcademicYearBase):
    pass


class AcademicYearUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=4, max_length=50)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: Optional[bool] = None
    status: Optional[str] = Field(default=None, pattern="^(active|archived)$")


class AcademicYearRead(AcademicYearBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class SemesterBase(BaseModel):
    academic_year_id: int
    name: str = Field(..., min_length=2, max_length=80)
    semester_number: int = Field(default=1, ge=1, le=12)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: bool = False
    status: str = Field(default="active", pattern="^(active|archived)$")


class SemesterCreate(SemesterBase):
    pass


class SemesterUpdate(BaseModel):
    academic_year_id: Optional[int] = None
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    semester_number: Optional[int] = Field(default=None, ge=1, le=12)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    is_current: Optional[bool] = None
    status: Optional[str] = Field(default=None, pattern="^(active|archived)$")


class SemesterRead(SemesterBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class BreakWindow(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")


class HolidayEntry(BaseModel):
    date: Optional[str] = None
    day_of_week: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=120)


class InstitutionalConfigUpdate(BaseModel):
    institution_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    working_days: Optional[List[str]] = None
    start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    slot_duration_minutes: Optional[int] = Field(default=None, ge=30, le=120)
    lunch_break_start: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    lunch_break_end: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    other_breaks: Optional[List[BreakWindow]] = None
    holidays: Optional[List[HolidayEntry]] = None
    academic_year_id: Optional[int] = None
    semester_id: Optional[int] = None
    timezone: Optional[str] = None
    solver_weights: Optional[Dict[str, int]] = None
    disruption_weights: Optional[Dict[str, int]] = None


class InstitutionalConfigRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    institution_name: str
    working_days: List[str]
    start_time: str
    end_time: str
    slot_duration_minutes: int
    lunch_break_start: Optional[str] = None
    lunch_break_end: Optional[str] = None
    other_breaks: List[Dict[str, Any]]
    holidays: List[Dict[str, Any]]
    academic_year_id: Optional[int] = None
    semester_id: Optional[int] = None
    timezone: str
    solver_weights: Dict[str, int]
    disruption_weights: Dict[str, int]
    is_active: bool
    created_at: datetime
    updated_at: datetime
