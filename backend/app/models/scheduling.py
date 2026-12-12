from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class Timetable(TimestampMixin, Base):
    """Versioned timetable artifact generated and validated by the backend."""

    __tablename__ = "timetables"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    academic_year_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_years.id", ondelete="SET NULL"), nullable=True
    )
    semester_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("semesters.id", ondelete="SET NULL"), nullable=True
    )
    department_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft", index=True)
    solver_status: Mapped[str] = mapped_column(String(30), nullable=False, default="UNKNOWN")
    generation_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    quality_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    soft_penalty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    required_sessions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    scheduled_sessions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unscheduled_sessions_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    validation_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    diagnostics: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    created_by: Mapped[str] = mapped_column(String(80), nullable=False, default="system")
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    sessions = relationship(
        "TimetableSession", back_populates="timetable", cascade="all, delete-orphan"
    )
    versions = relationship(
        "TimetableVersion", back_populates="timetable", cascade="all, delete-orphan"
    )
    conflicts = relationship(
        "ConflictReport", back_populates="timetable", cascade="all, delete-orphan"
    )


class TimetableSession(TimestampMixin, Base):
    """Single scheduled teaching block (lecture or consecutive lab)."""

    __tablename__ = "timetable_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    batch_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("batches.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    faculty_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("faculty.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    room_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    session_type: Mapped[str] = mapped_column(String(20), nullable=False, default="lecture")
    slot_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    slot_span: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="scheduled")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    timetable = relationship("Timetable", back_populates="sessions")
    batch = relationship("Batch", back_populates="sessions")
    subject = relationship("Subject", back_populates="sessions")
    faculty = relationship("Faculty", back_populates="sessions")
    room = relationship("Room", back_populates="sessions")


class SchedulingJob(TimestampMixin, Base):
    """Execution record for timetable solver and optimization runs."""

    __tablename__ = "scheduling_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="SET NULL"), nullable=True
    )
    job_type: Mapped[str] = mapped_column(String(30), nullable=False, default="generate")
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    solver_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="Queued")
    parameters: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    result_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TimetableVersion(TimestampMixin, Base):
    """Immutable snapshot of a timetable state for versioning and audit history."""

    __tablename__ = "timetable_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    timetable = relationship("Timetable", back_populates="versions")
