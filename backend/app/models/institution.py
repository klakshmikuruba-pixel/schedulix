from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class Department(TimestampMixin, Base):
    """Academic department (e.g., Computer Science, Electronics)."""

    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", index=True)

    batches = relationship("Batch", back_populates="department", passive_deletes=True)
    subjects = relationship("Subject", back_populates="department", passive_deletes=True)
    faculty_members = relationship("Faculty", back_populates="department", passive_deletes=True)


class AcademicYear(TimestampMixin, Base):
    """Academic year period (e.g., 2026-2027)."""

    __tablename__ = "academic_years"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")

    semesters = relationship("Semester", back_populates="academic_year", cascade="all, delete-orphan")
    batches = relationship("Batch", back_populates="academic_year", passive_deletes=True)


class Semester(TimestampMixin, Base):
    """Academic semester within an academic year."""

    __tablename__ = "semesters"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "name", name="uq_semester_year_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    academic_year_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    semester_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")

    academic_year = relationship("AcademicYear", back_populates="semesters")
    batches = relationship("Batch", back_populates="semester", passive_deletes=True)
    subjects = relationship("Subject", back_populates="semester", passive_deletes=True)


class InstitutionalConfiguration(TimestampMixin, Base):
    """Institution-wide scheduling hours, breaks, holidays, and objective weights."""

    __tablename__ = "institutional_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    institution_name: Mapped[str] = mapped_column(
        String(200), nullable=False, default="Schedulix Institute of Technology"
    )
    working_days: Mapped[List[str]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
    )
    start_time: Mapped[str] = mapped_column(String(5), nullable=False, default="09:00")
    end_time: Mapped[str] = mapped_column(String(5), nullable=False, default="17:00")
    slot_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    lunch_break_start: Mapped[Optional[str]] = mapped_column(String(5), nullable=True, default="13:00")
    lunch_break_end: Mapped[Optional[str]] = mapped_column(String(5), nullable=True, default="14:00")
    other_breaks: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    holidays: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    academic_year_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("academic_years.id", ondelete="SET NULL"), nullable=True
    )
    semester_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("semesters.id", ondelete="SET NULL"), nullable=True
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    solver_weights: Mapped[Dict[str, int]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
            "student_idle_gaps": 10,
            "faculty_consecutive_fatigue": 8,
            "faculty_workload_balance": 6,
            "room_changes": 5,
            "weekly_distribution": 7,
            "early_late_preference": 4,
            "consecutive_demanding": 5,
        },
    )
    disruption_weights: Mapped[Dict[str, int]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
            "moved_sessions": 25,
            "affected_faculty": 20,
            "affected_batches": 20,
            "room_changes": 10,
            "student_idle_gaps": 10,
            "workload_imbalance": 8,
            "time_deviation": 7,
        },
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
