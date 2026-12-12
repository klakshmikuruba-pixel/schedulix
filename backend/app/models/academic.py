from typing import Any, Dict, List, Optional

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.base import TimestampMixin


class Batch(TimestampMixin, Base):
    """Student cohort / section requiring weekly classes."""

    __tablename__ = "batches"
    __table_args__ = (
        UniqueConstraint(
            "department_id",
            "academic_year_id",
            "semester_id",
            "section",
            name="uq_batch_dept_year_sem_sec",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    academic_year_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("academic_years.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    semester_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("semesters.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    section: Mapped[str] = mapped_column(String(20), nullable=False, default="A")
    student_count: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")

    department = relationship("Department", back_populates="batches")
    academic_year = relationship("AcademicYear", back_populates="batches")
    semester = relationship("Semester", back_populates="batches")
    sessions = relationship("TimetableSession", back_populates="batch", passive_deletes=True)


class Subject(TimestampMixin, Base):
    """Course / Subject with weekly lecture and lab hour requirements."""

    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    semester_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("semesters.id", ondelete="SET NULL"), nullable=True, index=True
    )
    semester_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    subject_type: Mapped[str] = mapped_column(String(40), nullable=False, default="theory")
    weekly_lecture_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    weekly_laboratory_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    lecture_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    laboratory_duration: Mapped[int] = mapped_column(Integer, nullable=False, default=120)
    required_room_type: Mapped[str] = mapped_column(
        String(60), nullable=False, default="Classroom"
    )
    required_lab_room_type: Mapped[Optional[str]] = mapped_column(
        String(60), nullable=True, default="Computer Laboratory"
    )
    equipment_requirements: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    is_demanding: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    department = relationship("Department", back_populates="subjects")
    semester = relationship("Semester", back_populates="subjects")
    qualifications = relationship(
        "FacultySubjectQualification", back_populates="subject", cascade="all, delete-orphan"
    )
    sessions = relationship("TimetableSession", back_populates="subject", passive_deletes=True)


class Faculty(TimestampMixin, Base):
    """Faculty member with workload limit, qualifications, and availability."""

    __tablename__ = "faculty"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(180), nullable=False, unique=True, index=True)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    designation: Mapped[str] = mapped_column(
        String(100), nullable=False, default="Assistant Professor"
    )
    max_weekly_workload: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    unavailable_days: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    unavailable_time_slots: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    preferred_time_window: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")

    department = relationship("Department", back_populates="faculty_members")
    qualifications = relationship(
        "FacultySubjectQualification", back_populates="faculty", cascade="all, delete-orphan"
    )
    availability_windows = relationship(
        "FacultyAvailability", back_populates="faculty", cascade="all, delete-orphan"
    )
    sessions = relationship("TimetableSession", back_populates="faculty", passive_deletes=True)
    user_account = relationship("User", back_populates="faculty", uselist=False)
    requests = relationship("FacultyRequest", back_populates="faculty", cascade="all, delete-orphan")


class FacultySubjectQualification(TimestampMixin, Base):
    """Mapping of faculty members qualified to teach specific subjects."""

    __tablename__ = "faculty_subject_qualifications"
    __table_args__ = (
        UniqueConstraint("faculty_id", "subject_id", name="uq_faculty_subject"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proficiency_level: Mapped[str] = mapped_column(String(30), nullable=False, default="primary")

    faculty = relationship("Faculty", back_populates="qualifications")
    subject = relationship("Subject", back_populates="qualifications")


class FacultyAvailability(TimestampMixin, Base):
    """Granular weekly availability windows for faculty members."""

    __tablename__ = "faculty_availability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    preference_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    faculty = relationship("Faculty", back_populates="availability_windows")


class Room(TimestampMixin, Base):
    """Physical classroom or laboratory."""

    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("name", "building", name="uq_room_name_building"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    building: Mapped[str] = mapped_column(String(100), nullable=False, default="Main Block")
    room_type: Mapped[str] = mapped_column(String(60), nullable=False, default="Classroom", index=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    equipment: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    operational_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="active", index=True
    )

    availability_windows = relationship(
        "RoomAvailability", back_populates="room", cascade="all, delete-orphan"
    )
    sessions = relationship("TimetableSession", back_populates="room", passive_deletes=True)


class RoomAvailability(TimestampMixin, Base):
    """Granular weekly availability windows for rooms."""

    __tablename__ = "room_availability"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    room_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    day_of_week: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    room = relationship("Room", back_populates="availability_windows")
