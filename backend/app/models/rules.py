from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean, Column, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Table, Text, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


def utcnow():
    return datetime.now(timezone.utc)


holiday_brands = Table(
    "holiday_brands",
    Base.metadata,
    Column("holiday_id", Integer, ForeignKey("holidays.id", ondelete="CASCADE"), primary_key=True),
    Column("brand_id", Integer, ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True),
)


class WorkingRule(Base):
    __tablename__ = "working_rules"
    __table_args__ = (
        Index("ix_working_rules_brand_process", "brand_id", "process_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    rule_name: Mapped[str] = mapped_column(String(150), nullable=False)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True)
    calendar_type: Mapped[str] = mapped_column(String(50), nullable=False, default="SUNDAYS_AND_HOLIDAYS_OFF")
    min_staff_default: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    day_min_staff_overrides: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    brand = relationship("Brand", back_populates="working_rules")
    process = relationship("Process")


class SpecialOperatingDay(Base):
    __tablename__ = "special_operating_days"
    __table_args__ = (
        UniqueConstraint("brand_id", "process_id", "override_date", name="uq_special_day_brand_proc_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    brand_id: Mapped[int] = mapped_column(Integer, ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("processes.id", ondelete="CASCADE"), nullable=True)
    override_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    is_operating: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    min_staff: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    brand = relationship("Brand")
    process = relationship("Process")


class EmployeeAvailability(Base):
    __tablename__ = "employee_availability"
    __table_args__ = (
        UniqueConstraint("employee_id", "date", name="uq_employee_availability_date"),
        Index("ix_emp_avail_emp_date", "employee_id", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    availability_status: Mapped[str] = mapped_column(String(40), nullable=False, default="UNAVAILABLE")
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="availabilities")


class Leave(Base):
    __tablename__ = "leaves"
    __table_args__ = (
        Index("ix_leaves_emp_dates", "employee_id", "start_date", "end_date"),
        Index("ix_leaves_status", "approval_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    leave_type: Mapped[str] = mapped_column(String(40), nullable=False, default="PLANNED_LEAVE")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval_status: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    treat_pending_as_unavailable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    employee = relationship("Employee", back_populates="leaves")
    approved_by = relationship("User", foreign_keys=[approved_by_id])


class Holiday(Base):
    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope: Mapped[str] = mapped_column(String(30), default="COMPANY_WIDE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    applicable_brands = relationship("Brand", secondary=holiday_brands)
