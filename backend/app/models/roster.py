from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database.base import Base


def utcnow():
    return datetime.now(timezone.utc)


class Roster(Base):
    __tablename__ = "rosters"
    __table_args__ = (
        Index("ix_rosters_year_month", "year", "month"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    plan_strategy: Mapped[str] = mapped_column(String(40), default="BALANCED", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="DRAFT", nullable=False, index=True)
    pod_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pods.id", ondelete="SET NULL"), nullable=True)
    coverage_percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_required_slots: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    filled_slots: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mandatory_conflicts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    preference_violations_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    generated_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    assignments = relationship("RosterAssignment", back_populates="roster", cascade="all, delete-orphan")
    conflicts = relationship("SchedulingConflict", back_populates="roster", cascade="all, delete-orphan")
    history_entries = relationship("RosterHistory", back_populates="roster", cascade="all, delete-orphan")
    approvals = relationship("RosterApproval", back_populates="roster", cascade="all, delete-orphan")
    pod = relationship("Pod")
    generated_by = relationship("User", foreign_keys=[generated_by_id])
    approved_by = relationship("User", foreign_keys=[approved_by_id])


class RosterAssignment(Base):
    __tablename__ = "roster_assignments"
    __table_args__ = (
        Index("ix_roster_assign_roster_date", "roster_id", "roster_date"),
        Index("ix_roster_assign_emp_date", "employee_id", "roster_date"),
        Index("ix_roster_assign_brand_proc", "brand_id", "process_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(Integer, ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False)
    roster_date: Mapped[date] = mapped_column(Date, nullable=False)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("brands.id", ondelete="SET NULL"), nullable=True)
    process_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("processes.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="WORKING")
    is_manual_override: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    roster = relationship("Roster", back_populates="assignments")
    employee = relationship("Employee")
    brand = relationship("Brand")
    process = relationship("Process")


class SchedulingConflict(Base):
    __tablename__ = "scheduling_conflicts"
    __table_args__ = (
        Index("ix_conflicts_roster_status", "roster_id", "resolution_status"),
        Index("ix_conflicts_severity", "severity"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(Integer, ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False)
    conflict_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    employee_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    brand_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("brands.id", ondelete="SET NULL"), nullable=True)
    process_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("processes.id", ondelete="SET NULL"), nullable=True)
    conflict_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="HIGH")
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_replacement_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    resolution_status: Mapped[str] = mapped_column(String(30), default="OPEN", nullable=False)
    resolved_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    roster = relationship("Roster", back_populates="conflicts")
    employee = relationship("Employee", foreign_keys=[employee_id])
    suggested_replacement = relationship("Employee", foreign_keys=[suggested_replacement_employee_id])
    brand = relationship("Brand")
    process = relationship("Process")
    resolved_by = relationship("User", foreign_keys=[resolved_by_id])


class RosterHistory(Base):
    __tablename__ = "roster_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(Integer, ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    affected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    affected_employee_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    previous_state_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_state_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    roster = relationship("Roster", back_populates="history_entries")
    changed_by = relationship("User", foreign_keys=[changed_by_id])
    affected_employee = relationship("Employee", foreign_keys=[affected_employee_id])


class RosterApproval(Base):
    __tablename__ = "roster_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(Integer, ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False, index=True)
    pod_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("pods.id", ondelete="SET NULL"), nullable=True)
    reviewer_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    decision: Mapped[str] = mapped_column(String(30), default="PENDING", nullable=False)
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    roster = relationship("Roster", back_populates="approvals")
    pod = relationship("Pod")
    reviewer = relationship("User", foreign_keys=[reviewer_id])
