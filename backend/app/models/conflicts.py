from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class UnavailabilityReport(TimestampMixin, Base):
    """Reported temporary faculty unavailability or room outage."""

    __tablename__ = "unavailability_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    faculty_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=True, index=True
    )
    room_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=True, index=True
    )
    timetable_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")


class ConflictReport(TimestampMixin, Base):
    """Detected scheduling conflict or disruption event requiring resolution."""

    __tablename__ = "conflict_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    timetable_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unavailability_report_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("unavailability_reports.id", ondelete="SET NULL"), nullable=True
    )
    conflict_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="high")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    affected_session_ids: Mapped[List[int]] = mapped_column(JSON, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open", index=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    timetable = relationship("Timetable", back_populates="conflicts")
    recommendations = relationship(
        "ReschedulingRecommendation",
        back_populates="conflict_report",
        cascade="all, delete-orphan",
    )


class ReschedulingRecommendation(TimestampMixin, Base):
    """Ranked minimal-disruption rescheduling proposal for a conflict."""

    __tablename__ = "rescheduling_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    conflict_report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("conflict_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    timetable_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    disruption_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_changes: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    ripple_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    validation_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    applied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    conflict_report = relationship("ConflictReport", back_populates="recommendations")


class AuditLog(TimestampMixin, Base):
    """Immutable audit trail for imports, scheduling, conflicts, edits, and approvals."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(50), nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(80), nullable=False, default="admin")
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
