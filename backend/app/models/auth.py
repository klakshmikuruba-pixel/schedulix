from datetime import date, datetime
from typing import Any, Dict, Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class User(TimestampMixin, Base):
    """Authenticated user account for administrator or faculty portal access."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # "admin" | "faculty"
    faculty_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("faculty.id", ondelete="SET NULL"), nullable=True, unique=True, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    faculty = relationship("Faculty", back_populates="user_account")


class FacultyRequest(TimestampMixin, Base):
    """Faculty-submitted leave/unavailability or timetable change request reviewed by administrators."""

    __tablename__ = "faculty_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_type: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # "leave_unavailability" | "timetable_change"
    requested_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    day_of_week: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    timetable_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("timetables.id", ondelete="SET NULL"), nullable=True, index=True
    )
    session_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("timetable_sessions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    session_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    requested_change: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    preferred_day: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    preferred_start_time: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    preferred_room_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True
    )
    preferred_alternative: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    faculty_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )  # "pending" | "approved" | "rejected" | "resolved"
    admin_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    applied_changes: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    faculty = relationship("Faculty", back_populates="requests")
    timetable = relationship("Timetable")
    session = relationship("TimetableSession")
    preferred_room = relationship("Room")
    decided_by = relationship("User")
