from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class FacultyUnavailabilityRequest(BaseModel):
    timetable_id: int
    faculty_id: int
    day_of_week: str
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    effective_date: Optional[date] = None
    reason: str = Field(default="Faculty unavailable", min_length=2, max_length=500)


class RoomOutageRequest(BaseModel):
    timetable_id: int
    room_id: int
    day_of_week: str
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    effective_date: Optional[date] = None
    reason: str = Field(default="Room maintenance / outage", min_length=2, max_length=500)


class ReschedulingRecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    conflict_report_id: int
    timetable_id: int
    rank: int
    disruption_score: float
    explanation: str
    proposed_changes: List[Dict[str, Any]] = Field(default_factory=list)
    ripple_metrics: Dict[str, Any] = Field(default_factory=dict)
    validation_passed: bool
    status: str
    applied_at: Optional[datetime] = None
    created_at: datetime


class ConflictReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timetable_id: int
    unavailability_report_id: Optional[int] = None
    conflict_type: str
    severity: str
    title: str
    description: str
    affected_session_ids: List[int] = Field(default_factory=list)
    affected_sessions: List[Dict[str, Any]] = Field(default_factory=list)
    status: str
    resolution_notes: Optional[str] = None
    recommendations: List[ReschedulingRecommendationRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    entity_id: str
    action: str
    actor: str
    summary: str
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
