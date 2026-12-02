from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


def utcnow():
    return datetime.now(timezone.utc)


class Pod(Base):
    __tablename__ = "pods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    pod_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    pod_lead_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("employees.id", ondelete="SET NULL", use_alter=True, name="fk_pods_pod_lead_id"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employees = relationship("Employee", foreign_keys="Employee.pod_id", back_populates="pod")
    pod_lead = relationship("Employee", foreign_keys=[pod_lead_id], post_update=True)


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    department: Mapped[str] = mapped_column(String(100), default="Operations", nullable=False)
    designation: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    pod_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pods.id", ondelete="SET NULL"), nullable=True, index=True)
    date_of_joining: Mapped[date] = mapped_column(Date, nullable=False)
    employment_status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False, index=True)
    weekly_off_day: Mapped[str] = mapped_column(String(20), default="SUNDAY", nullable=False)
    preferred_weekly_off: Mapped[str | None] = mapped_column(String(20), nullable=True)
    max_brands_per_day: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    pod = relationship("Pod", foreign_keys=[pod_id], back_populates="employees")
    preferences = relationship("EmployeePreference", back_populates="employee", uselist=False, cascade="all, delete-orphan")
    assignments = relationship("EmployeeAssignment", back_populates="employee", cascade="all, delete-orphan")
    leaves = relationship("Leave", back_populates="employee", cascade="all, delete-orphan")
    availabilities = relationship("EmployeeAvailability", back_populates="employee", cascade="all, delete-orphan")
    user_account = relationship("User", foreign_keys="User.employee_id", back_populates="employee", uselist=False)


class EmployeePreference(Base):
    __tablename__ = "employee_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    preferred_weekly_off: Mapped[str | None] = mapped_column(String(20), nullable=True)
    preferred_working_days: Mapped[list | None] = mapped_column(JSON, nullable=True)
    workload_preference: Mapped[str] = mapped_column(String(30), default="BALANCED", nullable=False)
    max_consecutive_work_days: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    avoid_holiday_work: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="preferences")


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    brand_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False, index=True)
    default_calendar_type: Mapped[str] = mapped_column(String(50), default="SUNDAYS_AND_HOLIDAYS_OFF", nullable=False)
    min_daily_coverage: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    brand_processes = relationship("BrandProcess", back_populates="brand", cascade="all, delete-orphan")
    assignments = relationship("EmployeeAssignment", back_populates="brand", cascade="all, delete-orphan")
    working_rules = relationship("WorkingRule", back_populates="brand", cascade="all, delete-orphan")


class Process(Base):
    __tablename__ = "processes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    process_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    brand_processes = relationship("BrandProcess", back_populates="process", cascade="all, delete-orphan")
    assignments = relationship("EmployeeAssignment", back_populates="process", cascade="all, delete-orphan")


class BrandProcess(Base):
    __tablename__ = "brand_processes"
    __table_args__ = (
        UniqueConstraint("brand_id", "process_id", name="uq_brand_process"),
        Index("ix_brand_processes_brand_process", "brand_id", "process_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id: Mapped[int] = mapped_column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False)
    calendar_type: Mapped[str] = mapped_column(String(50), default="SUNDAYS_AND_HOLIDAYS_OFF", nullable=False)
    min_staff_required: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    brand = relationship("Brand", back_populates="brand_processes")
    process = relationship("Process", back_populates="brand_processes")


class EmployeeAssignment(Base):
    __tablename__ = "employee_assignments"
    __table_args__ = (
        UniqueConstraint("employee_id", "brand_id", "process_id", "start_date", name="uq_emp_brand_proc_start"),
        Index("ix_emp_assign_emp_status", "employee_id", "status"),
        Index("ix_emp_assign_brand_proc", "brand_id", "process_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id: Mapped[int] = mapped_column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=False)
    assignment_role: Mapped[str] = mapped_column(String(30), default="PRIMARY", nullable=False)
    workload_percentage: Mapped[int] = mapped_column(Integer, default=100, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="ACTIVE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="assignments")
    brand = relationship("Brand", back_populates="assignments")
    process = relationship("Process", back_populates="assignments")
